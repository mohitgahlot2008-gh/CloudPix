"""cloudpix-api: gives the website short-lived links, so no AWS keys live in the browser."""
import base64
import hmac
import json
import os
import re
import uuid

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION", "ap-south-1")
s3 = boto3.client(
    "s3",
    region_name=REGION,
    endpoint_url=f"https://s3.{REGION}.amazonaws.com",
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)

MAX_BYTES = 10 * 1024 * 1024
TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".pdf": "application/pdf"}


def reply(status, body):
    # CORS headers come from the Function URL settings, so none are added here.
    return {"statusCode": status, "headers": {"Content-Type": "application/json"}, "body": json.dumps(body)}


def lambda_handler(event, context):
    try:
        raw = event.get("body") or "{}"
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw).decode("utf-8")
        data = json.loads(raw)
        passcode = str(data.get("passcode", ""))
    except (ValueError, AttributeError):
        return reply(400, {"error": "Request must be a JSON object"})

    expected = os.environ.get("PASSCODE", "")
    if not expected or not hmac.compare_digest(passcode.encode(), expected.encode()):
        return reply(401, {"error": "Wrong passcode"})

    if data.get("action") == "upload":
        return create_upload(str(data.get("filename", "")))
    if data.get("action") == "status":
        return check_status(str(data.get("key", "")))
    return reply(400, {"error": "Unknown action"})


def create_upload(filename):
    stem, ext = os.path.splitext(os.path.basename(filename))
    ext = ext.lower()
    if ext not in TYPES:
        return reply(400, {"error": "Use a JPG, PNG, WEBP or PDF file"})

    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-")[:60] or "image"
    folder = f"uploads/{uuid.uuid4().hex[:12]}"  # stops two photo.jpg files overwriting each other
    key = f"{folder}/{stem}{ext}"
    content_type = TYPES[ext]

    post = s3.generate_presigned_post(
        Bucket=os.environ["UPLOAD_BUCKET"],
        Key=key,
        Fields={"Content-Type": content_type},
        Conditions=[{"Content-Type": content_type}, ["content-length-range", 1, MAX_BYTES]],
        ExpiresIn=300,
    )
    out_ext = ".jpg" if ext == ".pdf" else ext
    return reply(200, {"upload": post, "thumbnailKey": f"{folder}/{stem}_thumbnail{out_ext}"})


def check_status(key):
    if not key.startswith("uploads/") or "_thumbnail." not in key:
        return reply(400, {"error": "Invalid key"})

    bucket = os.environ["THUMBNAIL_BUCKET"]
    try:
        head = s3.head_object(Bucket=bucket, Key=key)
    except ClientError as error:
        if error.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
            return reply(200, {"ready": False})
        raise

    def link(**extra):
        return s3.generate_presigned_url(
            "get_object", Params={"Bucket": bucket, "Key": key, **extra}, ExpiresIn=900
        )

    name = key.rsplit("/", 1)[1]
    return reply(200, {
        "ready": True,
        "name": name,
        "size": head["ContentLength"],
        "viewUrl": link(),
        "downloadUrl": link(ResponseContentDisposition=f'attachment; filename="{name}"'),
    })
