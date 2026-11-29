import { StyleSheet, View } from "react-native";

type Props = { size?: number; glow?: boolean };

export function Robot({ size = 72, glow = false }: Props) {
  const face = size * 0.62;
  return (
    <View
      style={[
        styles.wrap,
        {
          width: size,
          height: size,
          borderRadius: size / 2,
          backgroundColor: glow ? "rgba(255,255,255,0.14)" : "#F3EEFF",
        },
      ]}
    >
      <View style={[styles.antenna, { height: size * 0.12, backgroundColor: glow ? "#FFFFFF" : "#7C5CFF" }]} />
      <View
        style={[
          styles.face,
          {
            width: face,
            height: face * 0.86,
            borderRadius: face * 0.28,
            backgroundColor: glow ? "#FFFFFF" : "#FFFFFF",
          },
        ]}
      >
        <View style={styles.eyes}>
          <View style={[styles.eye, { backgroundColor: "#5B4BFF" }]} />
          <View style={[styles.eye, { backgroundColor: "#5B4BFF" }]} />
        </View>
        <View style={styles.mouth} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { alignItems: "center", justifyContent: "center" },
  antenna: { width: 3, borderRadius: 2, marginBottom: 2 },
  face: { alignItems: "center", justifyContent: "center", gap: 6 },
  eyes: { flexDirection: "row", gap: 10 },
  eye: { width: 8, height: 10, borderRadius: 4 },
  mouth: { width: 14, height: 3, borderRadius: 2, backgroundColor: "#D9D3F5" },
});
