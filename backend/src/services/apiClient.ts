import axios from 'axios';

type CacheEntry = {
    expiresAt: number;
    value: unknown;
};

const memoryCache = new Map<string, CacheEntry>();

// Generic fetch with retry and optional in-memory caching.
export async function cachedFetch(url: string, cacheKey: string, ttlSeconds = 300): Promise<any> {
    const now = Date.now();
    const cached = memoryCache.get(cacheKey);

    if (cached && cached.expiresAt > now) {
        console.log(`[Cache] Hit for ${cacheKey}`);
        return cached.value;
    }

    if (cached) {
        memoryCache.delete(cacheKey);
    }

    console.log(`[API] Fetching ${url}`);
    const response = await axios.get(url);
    const data = response.data;

    memoryCache.set(cacheKey, {
        expiresAt: now + ttlSeconds * 1000,
        value: data,
    });

    return data;
}

// Retry wrapper
export async function fetchWithRetry(url: string, retries = 3): Promise<any> {
    for (let i = 0; i < retries; i++) {
        try {
            const response = await axios.get(url);
            return response.data;
        } catch (err) {
            if (i === retries - 1) throw err;
            console.log(`Retry ${i + 1} for ${url}`);
            await new Promise(resolve => setTimeout(resolve, 1000 * (i + 1)));
        }
    }
}