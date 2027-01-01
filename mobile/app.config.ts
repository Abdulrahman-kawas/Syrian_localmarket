import type { ExpoConfig } from 'expo/config';
// The working name lives in this one file.
import brand from './src/brand.json';

const BASALT = '#253035';

// Printed by `eas init`. Push needs it; everything else works without.
const projectId = process.env.EAS_PROJECT_ID;

// Where the web build lives when it is not alone at its address, for example "/app". Empty: at the root.
const baseUrl = process.env.EXPO_BASE_URL?.replace(/\/+$/, '');

const config: ExpoConfig = {
  name: brand.name,
  slug: 'localmarket',
  scheme: 'localmarket',
  version: '0.2.0',
  orientation: 'portrait',
  icon: './assets/images/icon.png',
  userInterfaceStyle: 'automatic',
  backgroundColor: '#ECEEEB',
  ios: {
    supportsTablet: true,
    bundleIdentifier: 'com.localmarket.app',
  },
  android: {
    package: 'com.localmarket.app',
    adaptiveIcon: {
      foregroundImage: './assets/images/android-icon-foreground.png',
      backgroundImage: './assets/images/android-icon-background.png',
      monochromeImage: './assets/images/android-icon-monochrome.png',
      backgroundColor: BASALT,
    },
  },
  web: {
    bundler: 'metro',
    // Language, theme and governorate come from the device, so there is nothing to render ahead of time.
    output: 'single',
    name: `${brand.name} | ${brand.nameLatin}`,
    lang: 'ar',
    favicon: './assets/images/favicon.png',
  },
  plugins: [
    'expo-router',
    'expo-secure-store',
    ['expo-notifications', { icon: './assets/images/android-icon-monochrome.png', color: BASALT }],
    'expo-sqlite',
    ['expo-localization', { supportsRTL: true, supportedLocales: ['ar', 'en'] }],
    [
      'expo-splash-screen',
      { image: './assets/images/splash-icon.png', imageWidth: 168, backgroundColor: BASALT },
    ],
  ],
  extra: projectId ? { eas: { projectId } } : undefined,
  experiments: { typedRoutes: true, reactCompiler: true, ...(baseUrl ? { baseUrl } : {}) },
};

export default config;
