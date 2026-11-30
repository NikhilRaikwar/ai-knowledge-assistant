import Ionicons from "@expo/vector-icons/Ionicons";
import type { ComponentProps, ComponentRef, ReactNode, Ref } from "react";
import { useRef } from "react";
import { Animated as NativeAnimated, Modal, PanResponder, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View, useWindowDimensions } from "react-native";
import type { StyleProp, TextInputProps, TextStyle, ViewStyle } from "react-native";
import Animated, { ReduceMotion, SlideInDown, useReducedMotion } from "react-native-reanimated";
import { SafeAreaView, useSafeAreaInsets } from "react-native-safe-area-context";

import { FolioMark } from "@/components/Artwork";
import { Entrance, reveal, Touch } from "@/components/Motion";
import { colors, contentWidth, fonts, radius, shadow, space, type } from "@/src/theme";

export type IconName = ComponentProps<typeof Ionicons>["name"];
export type Tone = "primary" | "neutral" | "success" | "danger" | "amber";

const tones = {
  primary: [colors.primarySoft, colors.primaryInk],
  neutral: [colors.background, colors.muted],
  success: [colors.successSoft, colors.successInk],
  danger: [colors.dangerSoft, colors.danger],
  amber: [colors.amberSoft, colors.amber],
} as const;

export function Copy({ children, variant = "body", muted, style, heading, numberOfLines }: {
  children: ReactNode; variant?: keyof typeof type; muted?: boolean; style?: StyleProp<TextStyle>; heading?: boolean; numberOfLines?: number;
}) {
  return <Text accessibilityRole={heading ? "header" : undefined} numberOfLines={numberOfLines} style={[{ color: muted ? colors.muted : colors.ink }, type[variant], style]}>{children}</Text>;
}

export function Glyph({ icon, tone = "primary", size = 40 }: { icon: IconName; tone?: Tone; size?: number }) {
  return <View aria-hidden style={[styles.glyph, { width: size, height: size, backgroundColor: tones[tone][0] }]}>
    <Ionicons name={icon} size={size < 40 ? 16 : 22} color={tones[tone][1]} />
  </View>;
}

export function BrandMark({ size = 40 }: { size?: number }) {
  return <View aria-hidden style={{ flexShrink: 0 }}><FolioMark size={size} /></View>;
}

export function Badge({ children, icon, tone = "neutral" }: { children: string; icon?: IconName; tone?: Tone }) {
  return <View style={[styles.badge, { backgroundColor: tones[tone][0] }]}>
    {icon ? <Ionicons aria-hidden name={icon} size={14} color={tones[tone][1]} /> : null}
    <Copy variant="caption" style={{ color: tones[tone][1], flexShrink: 1 }}>{children}</Copy>
  </View>;
}

export function Button({ label, icon, onPress, secondary, lime, disabled, style, iconOnly }: {
  label: string; icon?: IconName; onPress: () => void; secondary?: boolean; lime?: boolean; disabled?: boolean; style?: StyleProp<ViewStyle>; iconOnly?: boolean;
}) {
  const tint = secondary || lime ? colors.primaryInk : colors.surface;
  return <Touch feedback accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled }} onPress={onPress} disabled={disabled}
    style={[styles.button, secondary && styles.secondary, lime && styles.lime, iconOnly && styles.iconButton, style, disabled && styles.disabled]}>
    {icon ? <Ionicons aria-hidden name={icon} size={19} color={tint} /> : null}
    {!iconOnly ? <Copy variant="label" style={{ color: tint, flexShrink: 1, textAlign: "center" }}>{label}</Copy> : null}
  </Touch>;
}

export function Card({ children, style, elevated }: { children: ReactNode; style?: StyleProp<ViewStyle>; elevated?: boolean }) {
  return <View style={[styles.card, elevated && shadow, style]}>{children}</View>;
}

export function Input(props: TextInputProps & { ref?: Ref<ComponentRef<typeof TextInput>> }) {
  return <TextInput placeholderTextColor={colors.muted} {...props} style={[styles.input, props.style]} />;
}

export function Notice({ title, message, tone = "danger", action }: {
  title: string; message: string; tone?: Tone; action?: { label: string; run: () => void };
}) {
  return <View accessibilityLiveRegion="polite" style={[styles.notice, { backgroundColor: tones[tone][0] }]}>
    <Ionicons aria-hidden name={tone === "success" ? "checkmark-circle-outline" : "information-circle-outline"} size={21} color={tones[tone][1]} />
    <View style={styles.flex}>
      <Copy variant="label" style={{ color: tones[tone][1] }}>{title}</Copy>
      <Copy variant="small">{message}</Copy>
      {action ? <Pressable accessibilityRole="button" onPress={action.run} style={styles.noticeAction}><Copy variant="label" style={{ color: colors.primaryInk }}>{action.label}</Copy></Pressable> : null}
    </View>
  </View>;
}

export function EmptyState({ icon, title, message, action, illustration }: {
  icon: IconName; title: string; message: string; action?: { label: string; run: () => void }; illustration?: ReactNode;
}) {
  return <Card style={styles.empty}>
    {illustration ?? <Glyph icon={icon} size={48} />}
    <Copy variant="heading" heading>{title}</Copy>
    <Copy muted style={styles.centered}>{message}</Copy>
    {action ? <Button secondary label={action.label} onPress={action.run} /> : null}
  </Card>;
}

export function Skeletons({ label }: { label: string }) {
  return <View accessibilityLabel={label} accessibilityState={{ busy: true }} accessibilityLiveRegion="polite" style={styles.list}>
    {[0, 1, 2].map((row) => <Entrance key={row} delay={row * 48}><Card style={styles.skeleton}>
      <View style={styles.skeletonIcon} />
      <View style={[styles.flex, styles.list]}><View style={styles.skeletonLong} /><View style={styles.skeletonShort} /></View>
    </Card></Entrance>)}
  </View>;
}

export function Screen({ children }: { children: ReactNode }) {
  return <SafeAreaView edges={["top", "left", "right"]} style={styles.screen}>{children}</SafeAreaView>;
}

export function Rail({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const { width } = useWindowDimensions();
  return <View style={[styles.rail, { paddingHorizontal: width <= 360 ? space.lg : space.xl }, style]}>{children}</View>;
}

export function AppBar({ context, trailing, leading, compact }: { context?: string; trailing?: ReactNode; leading?: ReactNode; compact?: boolean }) {
  return <View style={styles.headerOuter}>
    <Rail style={styles.header}>
      {leading}
      <Animated.View entering={reveal}><BrandMark size={compact ? 42 : 48} /></Animated.View>
      <View style={styles.flex}>
        <Copy variant="heading" style={[styles.brand, compact && styles.brandCompact]}>folio.</Copy>
        <Copy variant="caption" muted>{context ?? "AI Knowledge Assistant"}</Copy>
      </View>
      {trailing}
    </Rail>
  </View>;
}

export function Sheet({ visible, title, subtitle, icon, onClose, children }: { visible: boolean; title: string; subtitle?: string; icon?: IconName; onClose: () => void; children: ReactNode }) {
  const insets = useSafeAreaInsets();
  const reduced = useReducedMotion();
  const drag = useRef(new NativeAnimated.Value(0)).current;
  const release = useRef(onClose);
  release.current = onClose;
  const pan = PanResponder.create({
    onMoveShouldSetPanResponder: (_, gesture) => gesture.dy > 6 && Math.abs(gesture.dy) > Math.abs(gesture.dx),
    onPanResponderMove: (_, gesture) => drag.setValue(Math.max(0, gesture.dy)),
    onPanResponderRelease: (_, gesture) => {
      if (gesture.dy > 65 || gesture.vy > 0.75) { drag.setValue(0); release.current(); }
      else NativeAnimated.spring(drag, { toValue: 0, useNativeDriver: Platform.OS !== "web" }).start();
    },
    onPanResponderTerminate: () => drag.setValue(0),
  });
  return <Modal transparent visible={visible} onRequestClose={onClose} animationType="none" statusBarTranslucent navigationBarTranslucent>
    <View style={styles.modalRoot}>
      <Animated.View entering={reveal} style={styles.scrim}><Pressable aria-hidden tabIndex={-1} onPress={onClose} style={StyleSheet.absoluteFill} /></Animated.View>
      <Animated.View entering={SlideInDown.springify().damping(28).stiffness(260).reduceMotion(ReduceMotion.System)} style={styles.sheetOuter}>
      <NativeAnimated.View accessibilityViewIsModal aria-modal accessibilityRole="dialog" accessibilityLabel={title} style={[styles.sheet, { paddingBottom: Math.max(space.md, insets.bottom), transform: [{ translateY: reduced ? 0 : drag }] }]}>
        <View aria-hidden style={styles.handleArea} {...pan.panHandlers}><View style={styles.handle} /></View>
        <View style={styles.sheetHeader}>
          {icon ? <Glyph icon={icon} size={48} /> : null}
          <View style={styles.flex}><Copy variant="heading" heading>{title}</Copy>{subtitle ? <Copy muted variant="small">{subtitle}</Copy> : null}</View>
          <Button label="Close" icon="close-outline" iconOnly secondary onPress={onClose} style={styles.round} />
        </View>
        <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={styles.sheetBody}>{children}</ScrollView>
      </NativeAnimated.View>
      </Animated.View>
    </View>
  </Modal>;
}

const styles = StyleSheet.create({
  flex: { flex: 1, minWidth: 0 },
  centered: { textAlign: "center" },
  screen: { flex: 1, backgroundColor: colors.background },
  rail: { width: "100%", maxWidth: contentWidth, alignSelf: "center" },
  list: { gap: space.sm },
  glyph: { alignItems: "center", justifyContent: "center", borderRadius: radius.md, flexShrink: 0 },
  badge: { alignSelf: "flex-start", flexDirection: "row", alignItems: "center", gap: space.xs, paddingHorizontal: space.sm, paddingVertical: space.xs, borderRadius: radius.pill },
  button: { backgroundColor: colors.primaryInk, minHeight: 48, borderRadius: radius.md, paddingHorizontal: space.lg, paddingVertical: 10, justifyContent: "center", alignItems: "center", flexDirection: "row", gap: space.sm },
  secondary: { backgroundColor: colors.primarySoft },
  lime: { backgroundColor: colors.lime },
  iconButton: { width: 48, paddingHorizontal: 0 },
  disabled: { opacity: 0.42 },
  card: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.lg, padding: space.lg },
  input: { color: colors.ink, fontFamily: fonts.sans, fontSize: 16, lineHeight: 22, minHeight: 48, borderRadius: radius.md, paddingHorizontal: space.md, paddingVertical: 12 },
  notice: { borderRadius: radius.md, padding: space.md, flexDirection: "row", alignItems: "flex-start", gap: space.sm },
  noticeAction: { minHeight: 44, alignSelf: "flex-start", justifyContent: "center" },
  empty: { alignItems: "center", gap: space.md, paddingVertical: space.xl },
  skeleton: { flexDirection: "row", gap: space.md, alignItems: "center" },
  skeletonIcon: { width: 40, height: 40, borderRadius: radius.md, backgroundColor: colors.primarySoft },
  skeletonLong: { width: "75%", height: 11, borderRadius: 8, backgroundColor: colors.border },
  skeletonShort: { width: "42%", height: 8, borderRadius: 8, backgroundColor: colors.background },
  headerOuter: { backgroundColor: colors.background },
  header: { flexDirection: "row", gap: space.md, alignItems: "center", paddingVertical: space.md },
  brand: { lineHeight: 38, fontSize: 36, letterSpacing: -1.4, color: colors.primaryInk },
  brandCompact: { lineHeight: 32, fontSize: 30 },
  modalRoot: { flex: 1, justifyContent: "flex-end", alignItems: "center" },
  scrim: { ...StyleSheet.absoluteFill, backgroundColor: "rgba(28,26,22,0.48)" },
  sheetOuter: { width: "100%", maxWidth: contentWidth, maxHeight: "88%" },
  sheet: { flexShrink: 1, backgroundColor: colors.background, borderTopLeftRadius: radius.xl, borderTopRightRadius: radius.xl, ...shadow },
  round: { borderRadius: radius.pill },
  handleArea: { minHeight: 24, justifyContent: "center", alignItems: "center", touchAction: "none" },
  handle: { height: 4, width: 40, borderRadius: 4, backgroundColor: "#ADA99C" },
  sheetHeader: { padding: space.lg, flexDirection: "row", alignItems: "center", gap: space.sm, borderBottomColor: colors.border, borderBottomWidth: 1 },
  sheetBody: { padding: space.lg, gap: space.lg },
});
