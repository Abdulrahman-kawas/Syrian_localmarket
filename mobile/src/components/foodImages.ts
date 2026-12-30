import type { Category } from '@/api/types';

/** The drawing that stands in for a missing photo. */
export const foodImages: Record<Category, number> = {
  bread: require('../../assets/food/bread.webp'),
  vegetables: require('../../assets/food/vegetables.webp'),
  fruit: require('../../assets/food/fruit.webp'),
  cooked: require('../../assets/food/cooked.webp'),
  sweets: require('../../assets/food/sweets.webp'),
  dairy_eggs: require('../../assets/food/dairy_eggs.webp'),
  meat: require('../../assets/food/meat.webp'),
  fish: require('../../assets/food/fish.webp'),
  pantry: require('../../assets/food/pantry.webp'),
  packaged: require('../../assets/food/packaged.webp'),
  frozen: require('../../assets/food/frozen.webp'),
  drinks: require('../../assets/food/drinks.webp'),
  snacks: require('../../assets/food/snacks.webp'),
  mixed_box: require('../../assets/food/mixed_box.webp'),
  other_food: require('../../assets/food/other_food.webp'),
};
