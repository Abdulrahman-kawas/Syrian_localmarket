import * as Haptics from 'expo-haptics';

// Phones without a vibrator reject these calls; that must never reach the user.
export const tapHaptic = () => void Haptics.selectionAsync().catch(() => {});
export const lockHaptic = () =>
  void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
export const errorHaptic = () =>
  void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error).catch(() => {});
