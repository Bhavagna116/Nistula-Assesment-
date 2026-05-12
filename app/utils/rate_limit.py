"""
rate_limit.py - Simple in-memory rate limiting.
"""

import time
from collections import defaultdict
from fastapi import Request, HTTPException, status

class RateLimiter:
    def __init__(self, calls: int, period: int):
        self.calls = calls
        self.period = period
        self.history = defaultdict(list)
    
    def check(self, request: Request):
        ip = request.client.host if request.client else "unknown"
        now = time.time()
        
        # Clean old timestamps
        self.history[ip] = [t for t in self.history[ip] if now - t < self.period]
        
        if len(self.history[ip]) >= self.calls:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded"
            )
        
        self.history[ip].append(now)

# 100 requests per minute per IP for testing/production needs
limiter = RateLimiter(calls=100, period=60)

async def rate_limit_dependency(request: Request):
    limiter.check(request)
