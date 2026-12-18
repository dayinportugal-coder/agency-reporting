# Wix / Velo image processing - sample code

Sample code for the upload -> external image API -> download flow. Endpoint, headers and response
fields (`result_url`, `job_id`) are placeholders and must be adapted to the chosen image API.

## Files
- `page-code.js`: page code. Visitor upload, browser-side resize, progress status, preview and download. Also supports selecting a photo from Wix Media (webmaster uploads from Google Drive).
- `imageApi.jsw`: backend web module. Stores the upload in Wix Media, calls the API with the key from Secrets Manager, handles sync and async (polling) APIs, retries on 5xx/429/timeouts, saves the result to Wix Media.
- `http-functions.js`: optional webhook receiver for async APIs that push results.

## Setup
1. Enable Dev Mode (Velo) on the site.
2. Add the page elements listed at the top of `page-code.js`.
3. Store the API key as a secret named `IMAGE_API_KEY` (Settings -> Secrets Manager).
4. Paste `imageApi.jsw` into Backend, and the page code into the page.
5. Test with desktop and mobile uploads, large phone photos and API errors.

## Latency checklist
- Resize to ~1600 px and compress before upload.
- Pass media URLs to the API instead of base64 when the API supports URLs.
- Show the local preview immediately and clear step-by-step status.
- Use webhooks instead of polling when the API offers them.
