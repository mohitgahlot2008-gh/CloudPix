# CloudPix

Serverless thumbnail generator on AWS. Upload a JPG, PNG, WEBP or PDF and get a small preview back.

## Architecture

```mermaid
flowchart LR
  W[Website] -- asks for upload link --> A[Lambda: cloudpix-api]
  W -- uploads file --> U[(S3: uploads)]
  U -- object-created event --> R[Lambda: cloudpix-resize]
  R -- saves thumbnail --> T[(S3: thumbnails)]
  A -- checks status, returns download link --> T
```

## Features
- Automatic resizing triggered by S3 uploads (longest side 400 px)
- First-page preview for PDF files
- Short-lived presigned URLs, so no AWS keys are in the browser
- Separate input and output buckets to prevent recursive triggers
- IAM policies limited to the S3 actions each function needs

## Tech stack
Amazon S3, AWS Lambda (Python 3.13), Lambda Function URL, IAM, AWS Amplify, Pillow, pypdfium2, HTML/CSS/JavaScript

## Project structure
| Folder | Contents |
| --- | --- |
| `frontend/` | Website |
| `lambda/` | The two Lambda functions |
| `iam/` | Inline policies (replace `YOURNAME`) |
| `scripts/` | Builds the Lambda layers |
| `screenshots/` | Screenshots of the running project |

## Setup
1. Create two private S3 buckets: `cloudpix-uploads-YOURNAME` and `cloudpix-thumbnails-YOURNAME`.
2. On the uploads bucket, add a CORS rule allowing `POST` from your site.
3. Run `bash scripts/build_layers.sh` and publish both zips as Lambda layers.
4. Create `cloudpix-resize` (512 MB, 30 s) with both layers and `THUMBNAIL_BUCKET`, `THUMBNAIL_SIZE`. Add an S3 "all object create events" trigger on the uploads bucket.
5. Create `cloudpix-api` with `UPLOAD_BUCKET`, `THUMBNAIL_BUCKET`, `PASSCODE`, and a Function URL (auth NONE, CORS: `POST`, header `content-type`).
6. Attach the matching policy from `iam/` to each function's role.
7. Put your Function URL and passcode in `frontend/index.html` and deploy it. **Never commit the real values.**

## Limitations
- One shared passcode, visible in the page source. Suitable for a demo, not a public service.
- Files are limited to 10 MB.
- Word and PowerPoint files must be saved as PDF first.
