// Page code (Velo) - upload -> external image API -> download
// Elements expected on the page:
//   #uploadButton   Upload Button (file type: Image)
//   #processButton  Button
//   #optionDropdown Dropdown (enhance | bw | sketch | vintage | removebg | upscale)
//   #statusText     Text
//   #previewImage   Image (result preview)
//   #downloadButton Button (download result)
//   #progressBar    optional Progress Bar / loader
//   #mediaRepeater  optional Repeater listing Media Manager files (webmaster / Google Drive uploads)

import { processImage, processMediaFile } from 'backend/imageApi.jsw';
import wixLocation from 'wix-location';

const MAX_SIDE = 1600;          // resize before upload to reduce latency
const JPEG_QUALITY = 0.86;
let selectedFile = null;
let selectedMediaUrl = null;
let resultUrl = null;

$w.onReady(() => {
    $w('#processButton').disable();
    $w('#downloadButton').hide();

    $w('#uploadButton').onChange(async () => {
        const files = $w('#uploadButton').value;
        if (!files || !files.length) return;
        selectedMediaUrl = null;
        setStatus('Preparing photo…');
        try {
            // Resize + compress in the browser: smaller upload, faster round trip
            selectedFile = await resizeImage(files[0], MAX_SIDE, JPEG_QUALITY);
            showLocalPreview(files[0]);
            $w('#processButton').enable();
            setStatus('Photo ready. Press Process.');
        } catch (err) {
            selectedFile = files[0]; // fall back to the original file
            $w('#processButton').enable();
        }
    });

    $w('#processButton').onClick(async () => {
        const option = $w('#optionDropdown').value || 'enhance';
        $w('#processButton').disable();
        $w('#downloadButton').hide();
        setStatus('Processing…');
        try {
            let result;
            if (selectedMediaUrl) {
                // Webmaster flow: photo already in Wix Media (e.g. uploaded from Google Drive)
                result = await processMediaFile(selectedMediaUrl, option);
            } else {
                const base64 = await fileToBase64(selectedFile);
                result = await processImage(base64, selectedFile.type || 'image/jpeg', option);
            }
            if (!result.ok) throw new Error(result.error || 'Processing failed');
            resultUrl = result.url;
            $w('#previewImage').src = resultUrl;           // preview
            $w('#downloadButton').show();
            setStatus('Done in ' + (result.ms / 1000).toFixed(1) + ' s. Your image is ready to download.');
        } catch (err) {
            console.error(err);
            setStatus('Sorry, the image could not be processed. Please try again.');
        } finally {
            $w('#processButton').enable();
        }
    });

    $w('#downloadButton').onClick(() => {
        if (resultUrl) wixLocation.to(resultUrl); // served with Content-Disposition or opened for saving
    });
});

// Called from the media repeater item button (webmaster selects a Drive/Media Manager photo)
export function selectMedia(url) {
    selectedMediaUrl = url;
    selectedFile = null;
    $w('#previewImage').src = url;
    $w('#processButton').enable();
    setStatus('Media photo selected. Press Process.');
}

function setStatus(text) { $w('#statusText').text = text; }

function showLocalPreview(file) {
    try { $w('#previewImage').src = URL.createObjectURL(file); } catch (e) { /* preview optional */ }
}

// Browser-side resize using canvas (runs on the visitor's device, no server time)
async function resizeImage(file, maxSide, quality) {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
    if (scale === 1 && file.size < 1.5 * 1024 * 1024) return file;
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', quality));
    return new File([blob], file.name.replace(/\.[^.]+$/, '') + '.jpg', { type: 'image/jpeg' });
}

function fileToBase64(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(',')[1]);
        reader.onerror = reject;
        reader.readAsDataURL(file);
    });
}
