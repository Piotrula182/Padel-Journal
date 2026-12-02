import type { NextConfig } from "next";

const config: NextConfig = {
  // Pakiety z monorepo są w TypeScripcie (bez builda), Next je transpiluje.
  transpilePackages: ["@padel/analysis", "@padel/db", "@padel/storage"],
};

export default config;
