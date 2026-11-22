// The one place the API settings are read. Next inlines process.env.NEXT_PUBLIC_* only as literal expressions.
const mode = process.env.NEXT_PUBLIC_API_MODE === 'live' ? 'live' : 'mock';

export const config = {
  mock: mode === 'mock',
  apiBase: process.env.NEXT_PUBLIC_API_BASE || (mode === 'mock' ? '/mock/api/v1' : '/api/v1'),
};
