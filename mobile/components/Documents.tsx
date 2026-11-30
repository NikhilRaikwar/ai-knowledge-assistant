import Ionicons from "@expo/vector-icons/Ionicons";
import { StyleSheet, View } from "react-native";
import { DocumentTypeIcon, Leaves } from "@/components/Artwork";
import { Badge, Button, Card, Copy } from "@/components/ui";
import { formatTimestamp } from "@/src/format";
import { colors, radius, space } from "@/src/theme";
import type { DocumentInfo } from "@/src/types";

export function DocumentCard({ document, compact = false }: { document: DocumentInfo; compact?: boolean }) {
  const metadata = document.chunk_count + (document.chunk_count === 1 ? " chunk" : " chunks");
  return <Card elevated style={[styles.document, compact && styles.compact]}>
    <DocumentTypeIcon filename={document.filename} size={compact ? 35 : 40} />
    <View style={styles.flex}>
      <Copy variant="label" numberOfLines={compact ? 1 : undefined}>{document.filename}</Copy>
      <Copy variant="small" muted>{metadata}</Copy>
      {!compact ? <Copy variant="small" muted>{formatTimestamp(document.uploaded_at)}</Copy> : null}
    </View>
    {!compact ? <Badge tone="success" icon="checkmark-circle">Indexed</Badge> : null}
  </Card>;
}

export function UploadBanner({ onPress, home = false }: { onPress: () => void; home?: boolean }) {
  return <View style={[styles.banner, home && styles.homeBanner]}>
    {!home ? <View pointerEvents="none" style={styles.leaves}><Leaves light /></View> : null}
    <View aria-hidden style={[styles.uploadIcon, home && styles.homeIcon]}>
      <Ionicons name={home ? "document-text-outline" : "cloud-upload-outline"} size={25} color={home ? colors.green : colors.surface} />
    </View>
    <View style={styles.flex}>
      <Copy variant="label" style={{ color: home ? colors.ink : colors.surface }}>{home ? "Upload Documents" : "Upload Document"}</Copy>
      <Copy variant="small" style={{ color: home ? colors.muted : "#F1F0DB" }}>PDF or TXT · 10 MiB max</Copy>
    </View>
    <Button label="Upload" lime={!home} icon={home ? "arrow-up-outline" : "arrow-forward-outline"} onPress={onPress} style={styles.cta} />
  </View>;
}

const styles = StyleSheet.create({
  flex: { flex: 1, minWidth: 0 },
  document: { flexDirection: "row", alignItems: "center", gap: space.md, paddingHorizontal: space.md, paddingVertical: space.md },
  compact: { gap: space.sm, paddingHorizontal: space.sm },
  banner: { position: "relative", overflow: "hidden", flexDirection: "row", alignItems: "center", gap: space.sm, padding: space.md, borderRadius: radius.lg, backgroundColor: colors.primary },
  homeBanner: { backgroundColor: colors.surface, borderWidth: 1, borderStyle: "dashed", borderColor: "#BFBFAC" },
  uploadIcon: { width: 44, height: 44, flexShrink: 0, alignItems: "center", justifyContent: "center", borderRadius: radius.md, backgroundColor: "#44614A" },
  homeIcon: { backgroundColor: colors.primarySoft },
  leaves: { ...StyleSheet.absoluteFill, opacity: .58 },
  cta: { flexShrink: 0, paddingHorizontal: space.md, borderRadius: radius.pill, minHeight: 45, flexDirection: "row-reverse" },
});
