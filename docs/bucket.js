/* Reconstructed from the token-bucket equations and verification cases in Book 3. */
(function (root) {
  'use strict';
  function makeBucket(capacity, refillPerSec, now = 0) {
    if (!Number.isFinite(capacity) || capacity <= 0 || !Number.isFinite(refillPerSec) || refillPerSec <= 0) {
      throw new RangeError('capacity and refill rate must be positive');
    }
    return { capacity, refillPerSec, tokens: capacity, lastRefill: now };
  }
  function tryConsume(bucket, cost = 1, now = 0) {
    const elapsed = Math.max(0, now - bucket.lastRefill);
    if (elapsed > 0) {
      bucket.tokens = Math.min(bucket.capacity, bucket.tokens + elapsed * bucket.refillPerSec);
      bucket.lastRefill = now;
    }
    const allowed = bucket.tokens >= cost;
    if (allowed) bucket.tokens -= cost;
    return { allowed, remaining: bucket.tokens, retryAfter: allowed ? 0 : (cost - bucket.tokens) / bucket.refillPerSec };
  }
  const api = { makeBucket, tryConsume };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.SentinelBucket = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
