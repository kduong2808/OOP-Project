module.exports = function accountConfig(request, response) {
  response.setHeader('Cache-Control', 'no-store');
  if (request.method !== 'GET') {
    response.setHeader('Allow', 'GET');
    return response.status(405).json({error: 'Method not allowed'});
  }

  const url = process.env.MATRIXLAB_SUPABASE_URL?.trim();
  const key = process.env.MATRIXLAB_SUPABASE_PUBLISHABLE_KEY?.trim();
  // The browser may receive only a Supabase publishable key.
  if (!/^https:\/\/[a-z0-9-]+\.supabase\.co\/?$/i.test(url || '') ||
      !/^sb_publishable_[A-Za-z0-9_-]+$/.test(key || '')) {
    return response.json({enabled: false});
  }
  return response.json({enabled: true, url, key});
};
