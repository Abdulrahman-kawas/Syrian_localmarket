import { Platform } from 'react-native';

// The Android emulator reaches the computer it runs on at 10.0.2.2.
const local = Platform.OS === 'android' ? 'http://10.0.2.2:8000/api/v1' : 'http://localhost:8000/api/v1';

export const API_URL = (process.env.EXPO_PUBLIC_API_URL || local).replace(/\/+$/, '');

/** The component gallery and pasted QR text: development, or a test build that asks for them. */
export const DEV_TOOLS = __DEV__ || process.env.EXPO_PUBLIC_DEV_TOOLS === '1';
