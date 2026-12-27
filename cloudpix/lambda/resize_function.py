"""cloudpix-resize: runs when an image lands in the uploads bucket."""
import io
import os
from urllib.parse import unquote_plus

import boto3
from PIL import Image, ImageOps

s3 = boto3.client("s3")

FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP", ".pdf": "JPEG"}


def first_page(data, max_side):
    """Draws page 1 of a PDF as a picture."""
    import pypdfium2 as pdfium  # from the pdf layer

    document = pdfium.PdfDocument(data)
    try:
        page = document[0]
        scale = max_side * 2 / max(page.get_size())
        return page.render(scale=scale).to_pil()
    finally:
        document.close()


def lambda_handler(event, context):
    target_bucket = os.environ["THUMBNAIL_BUCKET"]
    max_side = int(os.environ.get("THUMBNAIL_SIZE", "400"))
    created = []

    for record in event["Records"]:
        source_bucket = record["s3"]["bucket"]["name"]
        key = unquote_plus(record["s3"]["object"]["key"])

        # Writing back into the source bucket would trigger this function forever.
        if source_bucket == target_bucket:
            raise ValueError("THUMBNAIL_BUCKET must differ from the uploads bucket")

        stem, ext = os.path.splitext(key)
        image_format = FORMATS.get(ext.lower())
        if not image_format:
            print(f"Skipped (not a supported image): {key}")
            continue

        original = s3.get_object(Bucket=source_bucket, Key=key)["Body"].read()

        if ext.lower() == ".pdf":
            source = first_page(original, max_side)
        else:
            source = Image.open(io.BytesIO(original))

        with source as image:
            image.draft("RGB", (max_side * 2, max_side * 2))  # saves memory on big JPEGs
            image = ImageOps.exif_transpose(image)  # keeps phone photos upright
            image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            if image_format == "JPEG" and image.mode != "RGB":
                image = image.convert("RGB")
            output = io.BytesIO()
            image.save(output, format=image_format, quality=85)

        out_ext = ".jpg" if ext.lower() == ".pdf" else ext
        thumbnail_key = f"{stem}_thumbnail{out_ext}"
        s3.put_object(
            Bucket=target_bucket,
            Key=thumbnail_key,
            Body=output.getvalue(),
            ContentType=f"image/{image_format.lower()}",
        )
        print(f"{key}: {len(original)} bytes -> {thumbnail_key}: {output.tell()} bytes")
        created.append(thumbnail_key)

    return {"created": created}
