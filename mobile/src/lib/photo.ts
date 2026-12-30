import { File } from 'expo-file-system';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';
import { Platform } from 'react-native';
import { api } from '@/api/endpoints';
import type { Image } from '@/api/types';

const LONG_SIDE = 1600;

async function pick(source: 'camera' | 'library'): Promise<ImagePicker.ImagePickerAsset | null> {
  const options: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], quality: 1 };
  if (source === 'camera') {
    const permission = await ImagePicker.requestCameraPermissionsAsync();
    if (!permission.granted) return null;
  }
  const result =
    source === 'camera'
      ? await ImagePicker.launchCameraAsync(options)
      : await ImagePicker.launchImageLibraryAsync(options);
  return result.canceled ? null : (result.assets[0] ?? null);
}

/** Shrinks to what the app shows, on the phone, so a photo costs about 300 KB of mobile data and not 8 MB. */
async function shrink(asset: ImagePicker.ImagePickerAsset): Promise<string> {
  const context = ImageManipulator.manipulate(asset.uri);
  if (Math.max(asset.width, asset.height) > LONG_SIDE) {
    context.resize(asset.width >= asset.height ? { width: LONG_SIDE } : { height: LONG_SIDE });
  }
  const image = await context.renderAsync();
  const saved = await image.saveAsync({ format: SaveFormat.JPEG, compress: 0.75 });
  return saved.uri;
}

/** null when the user changed their mind. Re-encoding also drops the place the camera wrote into the file. */
export async function takePhoto(source: 'camera' | 'library'): Promise<Image | null> {
  const asset = await pick(source);
  if (!asset) return null;
  const uri = await shrink(asset);
  const form = new FormData();
  if (Platform.OS === 'web') form.append('file', await (await fetch(uri)).blob(), 'photo.jpg');
  else form.append('file', new File(uri) as unknown as Blob);
  return api.upload(form);
}
