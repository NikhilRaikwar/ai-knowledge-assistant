import * as Haptics from "expo-haptics";
import type { ComponentProps, ReactNode } from "react";
import { Platform, Pressable } from "react-native";
import type { StyleProp, ViewStyle } from "react-native";
import Animated, { Easing, FadeIn, FadeInDown, ReduceMotion, useAnimatedStyle, useReducedMotion, useSharedValue, withTiming } from "react-native-reanimated";

export const appear = (delay = 0, duration = 270) => FadeInDown.duration(duration)
  .delay(delay).easing(Easing.bezier(.2, .65, .3, 1)).reduceMotion(ReduceMotion.System);
export const reveal = FadeIn.duration(230).reduceMotion(ReduceMotion.System);

export function successFeedback() {
  if (Platform.OS !== "web") void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => undefined);
}

export function selectionFeedback() {
  if (Platform.OS !== "web") void Haptics.selectionAsync().catch(() => undefined);
}

type Props = Omit<ComponentProps<typeof Pressable>, "style"> & { style?: StyleProp<ViewStyle>; children: ReactNode; feedback?: boolean };
const AnimatedPressable = Animated.createAnimatedComponent(Pressable);

export function Touch({ feedback, style, onPress, ...props }: Props) {
  const reduced = useReducedMotion();
  const scale = useSharedValue(1);
  const motion = useAnimatedStyle(() => ({ transform: [{ scale: scale.value }] }));
  const press = (value: number) => { scale.value = withTiming(reduced ? 1 : value, { duration: 120 }); };
  return <AnimatedPressable {...props} style={[style, motion]}
    onPressIn={(event) => { press(.97); props.onPressIn?.(event); }}
    onPressOut={(event) => { press(1); props.onPressOut?.(event); }}
    onPress={onPress ? (event) => { if (feedback) selectionFeedback(); onPress(event); } : undefined} />;
}

export function Entrance({ children, delay = 0, style }: { children: ReactNode; delay?: number; style?: StyleProp<ViewStyle> }) {
  return <Animated.View entering={appear(delay)} style={style}>{children}</Animated.View>;
}
