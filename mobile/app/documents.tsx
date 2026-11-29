import { Ionicons } from "@expo/vector-icons";
import { useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { ScreenHeader } from "@/components/ScreenHeader";
import { listDocuments } from "@/src/api";
import { relativeDay } from "@/src/format";
import { colors } from "@/src/theme";
import type { DocumentInfo } from "@/src/types";
import { router } from "expo-router";

export default function DocumentsScreen() {
  const insets = useSafeAreaInsets();
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setDocuments(await listDocuments());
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

  return (
    <View style={[styles.screen, { paddingTop: insets.top + 8 }]}>
      <ScreenHeader title="Documents" onBack={() => router.replace("/home")} />
      <ScrollView contentContainerStyle={[styles.content, { paddingBottom: insets.bottom + 24 }]}>
        {error ? <Text style={styles.error}>{error}</Text> : null}
        {documents.length === 0 && !error ? (
          <Text style={styles.empty}>No documents yet. Upload a PDF or TXT file from Home.</Text>
        ) : null}
        {documents.map((document) => (
          <View key={document.id} style={styles.card}>
            <View style={styles.icon}>
              <Ionicons
                name={document.filename.toLowerCase().endsWith(".pdf") ? "document" : "document-text"}
                size={20}
                color={colors.primary}
              />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.name}>{document.filename}</Text>
              <Text style={styles.meta}>
                {document.chunk_count} chunks · {relativeDay(document.uploaded_at)}
              </Text>
            </View>
          </View>
        ))}
        <Pressable style={styles.add} onPress={() => router.push("/upload")}>
          <Ionicons name="add" size={18} color="#FFFFFF" />
          <Text style={styles.addText}>Upload PDF or TXT</Text>
        </Pressable>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { padding: 18, gap: 12 },
  error: { color: colors.danger },
  empty: { color: colors.muted, fontSize: 15, lineHeight: 22 },
  card: {
    flexDirection: "row",
    gap: 12,
    alignItems: "center",
    backgroundColor: colors.card,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 14,
  },
  icon: {
    width: 40,
    height: 40,
    borderRadius: 12,
    backgroundColor: colors.lavender,
    alignItems: "center",
    justifyContent: "center",
  },
  name: { color: colors.ink, fontWeight: "700", fontSize: 16 },
  meta: { color: colors.muted, marginTop: 2 },
  add: {
    marginTop: 8,
    backgroundColor: colors.primary,
    borderRadius: 24,
    minHeight: 48,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
  },
  addText: { color: "#FFFFFF", fontWeight: "700" },
});
