// backend/http-functions.js (optional)
// If the external image API supports webhooks, it can notify this endpoint when a job finishes,
// instead of polling. Store the result keyed by job_id (e.g. Wix Data collection "imageJobs").

import { ok, badRequest } from 'wix-http-functions';
import wixData from 'wix-data';
import { getSecret } from 'wix-secrets-backend';

export async function post_imageApiWebhook(request) {
    const secret = await getSecret('IMAGE_API_WEBHOOK_SECRET');
    if (request.headers['x-webhook-secret'] !== secret) return badRequest({ body: { error: 'unauthorized' } });
    const body = await request.body.json();
    if (!body.job_id) return badRequest({ body: { error: 'missing job_id' } });
    await wixData.save('imageJobs', {
        _id: body.job_id,
        status: body.status,
        resultUrl: body.result_url || null,
        updatedAt: new Date()
    }, { suppressAuth: true });
    return ok({ body: { received: true } });
}
