import { Image } from 'expo-image';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import type { Category, Image as ApiImage } from '@/api/types';
import { useTheme } from '@/theme/ThemeProvider';
import { nightImageOpacity } from '@/theme/tokens';
import { foodImages } from './foodImages';

interface FoodPhotoProps {
  image: ApiImage | null;
  category: Category;
  /** The API has three widths; ask for the smallest that is sharp enough. */
  width?: 'w240' | 'w640' | 'w1280';
  style?: StyleProp<ViewStyle>;
}

/** The offer's photo on its own average colour, or the food's drawing on a quiet plate of the governorate. */
export function FoodPhoto({ image, category, width = 'w240', style }: FoodPhotoProps) {
  const { plate, scheme } = useTheme();
  const opacity = scheme === 'dark' ? nightImageOpacity : 1;
  return (
    <View aria-hidden style={[styles.box, { backgroundColor: image?.color ?? plate }, style]}>
      <Image
        source={image ? { uri: image[width] } : (foodImages[category] ?? foodImages.other_food)}
        recyclingKey={image?.id ?? category}
        contentFit={image ? 'cover' : 'contain'}
        style={[image ? styles.photo : styles.drawing, { opacity }]}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  box: { overflow: 'hidden', alignItems: 'center', justifyContent: 'center' },
  photo: { width: '100%', height: '100%' },
  drawing: { width: '84%', height: '84%', maxWidth: 200, maxHeight: 200 },
});
