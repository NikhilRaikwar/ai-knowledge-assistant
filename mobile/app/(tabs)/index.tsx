import { Ionicons } from "@expo/vector-icons";
import * as DocumentPicker from "expo-document-picker";
import { useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";

import { API_URL, getHealth, listDocuments, uploadDocument } from "@/src/api";
import { formatTimestamp } from "@/src/format";
import { colors } from "@/src/theme";
import type { DocumentInfo, HealthInfo } from "@/src/types";

export default function DocumentsScreen() {
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);

  const load = useCallback(async () => {
    try {
      const [nextHealth, nextDocuments] = await Promise.all([getHealth(), listDocuments()]);
      setHealth(nextHealth);
      setDocuments(nextDocuments);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load documents");
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      void load();
    }, [load]),
  );

  async function refresh() {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  }

  async function pickAndUpload() {
    const picked = await DocumentPicker.getDocumentAsync({
      type: ["application/pdf", "text/plain", "text/*"],
      copyToCacheDirectory: true,
      multiple: false,
    });
    if (picked.canceled || !picked.assets[0]) return;
    const asset = picked.assets[0];
    setUploading(true);
    setProgress(0);
    setError(null);
    try {
      await uploadDocument(asset, setProgress);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.content}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => void refresh()} tintColor={colors.primary} />}
    >
      <Text style={styles.lead}>Upload a PDF or TXT file. Questions in Chat search what you upload.</Text>
      <View style={styles.status}>
        <View style={[styles.dot, { backgroundColor: error ? colors.danger : colors.primary }]} />
        <Text style={styles.statusText}>
          {error
            ? `Not connected · ${API_URL}`
            : health
              ? `${health.llm_mode === "heuristic" ? "Offline mode" : health.model} · ${health.embeddings} · ${documents.length} document${documents.length === 1 ? "" : "s"}`
              : "Connecting…"}
        </Text>
      </View>
      {health?.llm_mode === "heuristic" && !error ? (
        <Text style={styles.note}>
          No OpenRouter key is set, so answers are assembled from retrieved text. Add OPENROUTER_API_KEY for the full model.
        </Text>
      ) : null}

      <Pressable
        style={[styles.upload, uploading && styles.uploadDisabled]}
        onPress={() => void pickAndUpload()}
        disabled={uploading}
        accessibilityRole="button"
      >
        {uploading ? (
          <ActivityIndicator color="#FFFFFF" />
        ) : (
          <Ionicons name="cloud-upload-outline" size={20} color="#FFFFFF" />
        )}
        <Text style={styles.uploadText}>{uploading ? `Uploading ${Math.round(progress * 100)}%` : "Upload PDF or TXT"}</Text>
      </Pressable>
      {uploading ? (
        <View style={styles.track}>
          <View style={[styles.bar, { width: `${Math.max(4, Math.round(progress * 100))}%` }]} />
        </View>
      ) : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}

      {documents.length === 0 && !error ? (
        <View style={styles.empty}>
          <Text style={styles.emptyTitle}>No documents yet</Text>
          <Text style={styles.emptyBody}>The sample handbook is samples/hr_policy.txt in the repository.</Text>
        </View>
      ) : null}

      {documents.map((document) => (
        <View key={document.id} style={styles.card}>
          <Ionicons name="document-text-outline" size={22} color={colors.primary} />
          <View style={styles.cardBody}>
            <Text style={styles.filename}>{document.filename}</Text>
            <Text style={styles.meta}>
              {document.chunk_count} chunk{document.chunk_count === 1 ? "" : "s"} · {formatTimestamp(document.uploaded_at)}
            </Text>
          </View>
        </View>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  content: { padding: 16, gap: 12, paddingBottom: 32 },
  lead: { color: colors.ink, fontSize: 16, lineHeight: 22 },
  status: { flexDirection: "row", alignItems: "center", gap: 8 },
  dot: { width: 8, height: 8, borderRadius: 4 },
  statusText: { color: colors.muted, fontSize: 13, flex: 1 },
  note: { color: colors.muted, fontSize: 13, lineHeight: 18 },
  upload: {
    backgroundColor: colors.primary,
    borderRadius: 12,
    minHeight: 48,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
  },
  uploadDisabled: { opacity: 0.8 },
  uploadText: { color: "#FFFFFF", fontSize: 16, fontWeight: "700" },
  track: { height: 6, backgroundColor: colors.line, borderRadius: 99, overflow: "hidden" },
  bar: { height: 6, backgroundColor: colors.primary },
  error: { color: colors.danger, fontSize: 14, lineHeight: 20 },
  empty: {
    backgroundColor: colors.card,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 16,
    gap: 4,
  },
  emptyTitle: { color: colors.ink, fontSize: 16, fontWeight: "700" },
  emptyBody: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  card: {
    backgroundColor: colors.card,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 14,
    flexDirection: "row",
    gap: 12,
    alignItems: "center",
  },
  cardBody: { flex: 1, gap: 2 },
  filename: { color: colors.ink, fontSize: 16, fontWeight: "700" },
  meta: { color: colors.muted, fontSize: 13 },
});
