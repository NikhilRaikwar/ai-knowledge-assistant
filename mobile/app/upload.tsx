import { Ionicons } from "@expo/vector-icons";
import * as DocumentPicker from "expo-document-picker";
import { router } from "expo-router";
import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { ScreenHeader } from "@/components/ScreenHeader";
import { uploadDocument, type PickedFile } from "@/src/api";
import { formatBytes } from "@/src/format";
import { colors } from "@/src/theme";

const STEPS = ["Extracting content", "Splitting into chunks", "Generating embeddings", "Storing in knowledge base"];

export default function UploadScreen() {
  const insets = useSafeAreaInsets();
  const [file, setFile] = useState<PickedFile | null>(null);
  const [size, setSize] = useState<number | null>(null);
  const [progress, setProgress] = useState(0);
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function choose() {
    const picked = await DocumentPicker.getDocumentAsync({
      type: ["application/pdf", "text/plain", "text/*"],
      copyToCacheDirectory: true,
      multiple: false,
    });
    if (picked.canceled || !picked.assets[0]) return;
    const asset = picked.assets[0];
    setFile(asset);
    setSize(asset.size ?? null);
    setError(null);
  }

  async function process() {
    if (!file || processing) return;
    setProcessing(true);
    setProgress(0.08);
    setError(null);
    try {
      await uploadDocument(file, (ratio) => setProgress(Math.max(0.08, Math.min(ratio, 0.92))));
      setProgress(1);
      setTimeout(() => router.replace("/home"), 900);
    } catch (err) {
      setProcessing(false);
      setProgress(0);
      setError(err instanceof Error ? err.message : "Upload failed");
    }
  }

  return (
    <View style={[styles.screen, { paddingTop: insets.top + 8 }]}>
      <ScreenHeader title={processing ? "" : "Upload Document"} />
      {processing ? (
        <View style={styles.processing}>
          <View style={styles.fileBadge}>
            <Ionicons name="document-text" size={36} color={colors.primary} />
          </View>
          <Text style={styles.processingTitle}>Processing Document...</Text>
          {STEPS.map((label, index) => {
            const activeIndex = progress >= 1 ? STEPS.length : progress >= 0.75 ? 3 : progress >= 0.45 ? 2 : progress >= 0.2 ? 1 : 0;
            const done = index < activeIndex;
            const active = index === activeIndex;
            return (
              <View key={label} style={styles.step}>
                {done ? (
                  <Ionicons name="checkmark-circle" size={20} color={colors.success} />
                ) : active ? (
                  <View style={styles.spinner} />
                ) : (
                  <Ionicons name="ellipse-outline" size={20} color="#C8C4D8" />
                )}
                <Text style={[styles.stepText, done && styles.stepDone]}>{label}</Text>
              </View>
            );
          })}
          <View style={styles.track}>
            <View style={[styles.bar, { width: `${Math.round(progress * 100)}%` }]} />
          </View>
        </View>
      ) : (
        <View style={styles.body}>
          <Pressable style={styles.drop} onPress={() => void choose()}>
            <Ionicons name="cloud-upload-outline" size={42} color={colors.primary} />
            <Text style={styles.dropTitle}>Upload PDF or TXT</Text>
            <Text style={styles.dropDetail}>Drag & drop or choose a file from your device</Text>
            <View style={styles.choose}>
              <Text style={styles.chooseText}>Choose File</Text>
            </View>
          </Pressable>
          {file ? (
            <View style={styles.selected}>
              <Ionicons name="document" size={22} color="#E15B64" />
              <View style={{ flex: 1 }}>
                <Text style={styles.fileName}>{file.name}</Text>
                <Text style={styles.fileMeta}>{formatBytes(size) || "Ready to process"}</Text>
              </View>
              <Pressable onPress={() => setFile(null)} hitSlop={8} accessibilityLabel="Remove file">
                <Ionicons name="close" size={20} color={colors.muted} />
              </Pressable>
            </View>
          ) : null}
          {error ? <Text style={styles.error}>{error}</Text> : null}
          <View style={{ flex: 1 }} />
          <Pressable
            style={[styles.process, !file && styles.processOff, { marginBottom: Math.max(insets.bottom, 16) }]}
            disabled={!file}
            onPress={() => void process()}
          >
            <Ionicons name="sparkles" size={18} color="#FFFFFF" />
            <Text style={styles.processText}>Process Document</Text>
          </Pressable>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  body: { flex: 1, paddingHorizontal: 20, gap: 16 },
  drop: {
    marginTop: 12,
    borderWidth: 1.5,
    borderStyle: "dashed",
    borderColor: "#D5CBF5",
    backgroundColor: "#F8F5FF",
    borderRadius: 24,
    alignItems: "center",
    paddingVertical: 36,
    paddingHorizontal: 20,
    gap: 8,
  },
  dropTitle: { color: colors.ink, fontSize: 18, fontWeight: "800", marginTop: 6 },
  dropDetail: { color: colors.muted, fontSize: 13, textAlign: "center" },
  choose: {
    marginTop: 10,
    backgroundColor: colors.primary,
    borderRadius: 22,
    paddingHorizontal: 22,
    paddingVertical: 10,
  },
  chooseText: { color: "#FFFFFF", fontWeight: "700" },
  selected: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    backgroundColor: colors.card,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 12,
  },
  fileName: { color: colors.ink, fontWeight: "700" },
  fileMeta: { color: colors.muted, fontSize: 12, marginTop: 2 },
  error: { color: colors.danger, fontSize: 14 },
  process: {
    backgroundColor: colors.primary,
    borderRadius: 28,
    minHeight: 54,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
  },
  processOff: { opacity: 0.45 },
  processText: { color: "#FFFFFF", fontSize: 16, fontWeight: "700" },
  processing: { flex: 1, paddingHorizontal: 28, paddingTop: 36, gap: 16 },
  fileBadge: {
    alignSelf: "center",
    width: 84,
    height: 84,
    borderRadius: 24,
    backgroundColor: colors.lavender,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 8,
  },
  processingTitle: { textAlign: "center", color: colors.ink, fontSize: 22, fontWeight: "800", marginBottom: 8 },
  step: { flexDirection: "row", alignItems: "center", gap: 10 },
  spinner: {
    width: 18,
    height: 18,
    borderRadius: 9,
    borderWidth: 2,
    borderColor: "#E4DEFF",
    borderTopColor: colors.primary,
  },
  stepText: { color: colors.muted, fontSize: 16 },
  stepDone: { color: colors.ink, fontWeight: "600" },
  track: { height: 8, backgroundColor: "#E6E1F4", borderRadius: 99, overflow: "hidden", marginTop: 12 },
  bar: { height: 8, backgroundColor: colors.primary },
});
