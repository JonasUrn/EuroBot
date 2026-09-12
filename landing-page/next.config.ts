import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  // Emits .next/standalone, a self-contained server with only the
  // dependencies actually imported. The Docker image copies that
  // instead of the whole node_modules tree.
  output: 'standalone',
  reactCompiler: true,
};

export default nextConfig;
