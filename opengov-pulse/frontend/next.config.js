/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  async rewrites() {
    return [
      {
        source: '/api/budget/:path*',
        destination: 'http://budget-service:8000/api/v1/:path*',
      },
      {
        source: '/api/legislative/:path*',
        destination: 'http://legislative-service:8000/api/v1/:path*',
      },
      {
        source: '/api/judicial/:path*',
        destination: 'http://judicial-service:8000/api/v1/:path*',
      },
      {
        source: '/api/citizen/:path*',
        destination: 'http://citizen-service:8000/api/v1/:path*',
      },
      {
        source: '/api/anomaly/:path*',
        destination: 'http://anomaly-service:8000/api/v1/:path*',
      },
      {
        source: '/api/data/:path*',
        destination: 'http://data-service:8000/api/v1/:path*',
      },
    ];
  },
};

module.exports = nextConfig;
