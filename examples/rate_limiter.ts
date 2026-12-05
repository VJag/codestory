export interface RateLimitConfig {
  windowMs: number;
  maxRequests: number;
}

interface Bucket {
  count: number;
  resetAt: number;
}

export class SlidingWindowLimiter {
  private readonly buckets = new Map<string, Bucket>();

  constructor(private readonly config: RateLimitConfig) {
    if (config.windowMs <= 0 || config.maxRequests <= 0) {
      throw new Error("windowMs and maxRequests must be positive");
    }
  }

  allow(clientId: string, now = Date.now()): { allowed: boolean; remaining: number } {
    const existing = this.buckets.get(clientId);
    if (!existing || now >= existing.resetAt) {
      this.buckets.set(clientId, { count: 1, resetAt: now + this.config.windowMs });
      return { allowed: true, remaining: this.config.maxRequests - 1 };
    }

    if (existing.count >= this.config.maxRequests) {
      return { allowed: false, remaining: 0 };
    }

    existing.count += 1;
    return { allowed: true, remaining: this.config.maxRequests - existing.count };
  }
}
