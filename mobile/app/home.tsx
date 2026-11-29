import { Ionicons } from "@expo/vector-icons";
import { router, useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { BottomDock } from "@/components/BottomDock";
import { Robot } from "@/components/Robot";
import { listDocuments } from "@/src/api";
import { relativeDay } from "@/src/format";
import { colors } from "@/src/theme";
import type { DocumentInfo } from "@/src/types";

const clockPrompt = "What is the current date and time?";

export default function HomeScreen() {
  const insets = useSafeAreaInsets();
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);

  useFocusEffect(
    useCallback(() => {
      listDocuments().then(setDocuments).catch(() => setDocuments([]));
    }, []),
  );

  return (
    <View style={styles.screen}>
      <ScrollView contentContainerStyle={[styles.content, { paddingTop: insets.top + 12 }]}>
        <View style={styles.header}>
          <View style={styles.brand}>
            <Robot size={42} />
            <Text style={styles.brandText}>AI Knowledge{"\n"}Assistant</Text>
          </View>
          <Ionicons name="notifications-outline" size={22} color={colors.ink} />
        </View>

        <View style={styles.grid}>
          <Action
            title="Upload Document"
            detail="PDF, TXT"
            icon="cloud-upload-outline"
            background={colors.lavender}
            tint={colors.lavenderText}
            onPress={() => router.push("/upload")}
          />
          <Action
            title="Ask Question"
            detail="Get answers from your docs"
            icon="chatbubble-ellipses-outline"
            background={colors.blue}
            tint={colors.blueText}
            onPress={() => router.push("/chat")}
          />
          <Action
            title="My Tasks"
            detail="View and manage your tasks"
            icon="checkbox-outline"
            background={colors.green}
            tint={colors.greenText}
            onPress={() => router.push("/tasks")}
          />
          <Action
            title="Date & Time"
            detail="Get current date and time"
            icon="time-outline"
            background={colors.peach}
            tint={colors.peachText}
            onPress={() => router.push({ pathname: "/chat", params: { ask: clockPrompt } })}
          />
        </View>

        <View style={styles.sectionHead}>
          <Text style={styles.section}>Recent Documents</Text>
          <Pressable onPress={() => router.push("/documents")}>
            <Text style={styles.seeAll}>See All</Text>
          </Pressable>
        </View>
        {documents.length === 0 ? (
          <Text style={styles.empty}>Upload a PDF or TXT file to start asking questions.</Text>
        ) : (
          documents.slice(0, 4).map((document) => (
            <Pressable key={document.id} style={styles.doc} onPress={() => router.push("/documents")}>
              <View style={styles.docIcon}>
                <Ionicons
                  name={document.filename.toLowerCase().endsWith(".pdf") ? "document" : "document-text"}
                  size={18}
                  color={document.filename.toLowerCase().endsWith(".pdf") ? "#E15B64" : colors.primary}
                />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.docName}>{document.filename}</Text>
                <Text style={styles.docMeta}>
                  {document.chunk_count} chunks · {relativeDay(document.uploaded_at)}
                </Text>
              </View>
            </Pressable>
          ))
        )}
      </ScrollView>
      <BottomDock active="home" />
    </View>
  );
}

function Action({
  title,
  detail,
  icon,
  background,
  tint,
  onPress,
}: {
  title: string;
  detail: string;
  icon: keyof typeof Ionicons.glyphMap;
  background: string;
  tint: string;
  onPress: () => void;
}) {
  return (
    <Pressable style={[styles.action, { backgroundColor: background }]} onPress={onPress}>
      <Ionicons name={icon} size={22} color={tint} />
      <Text style={styles.actionTitle}>{title}</Text>
      <Text style={styles.actionDetail}>{detail}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { paddingHorizontal: 18, paddingBottom: 24, gap: 14 },
  header: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 6 },
  brand: { flexDirection: "row", alignItems: "center", gap: 10 },
  brandText: { color: colors.ink, fontSize: 18, fontWeight: "800", lineHeight: 22 },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 12 },
  action: { width: "47%", borderRadius: 18, padding: 14, minHeight: 118, gap: 6 },
  actionTitle: { color: colors.ink, fontSize: 15, fontWeight: "800" },
  actionDetail: { color: colors.muted, fontSize: 12, lineHeight: 16 },
  sectionHead: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginTop: 6 },
  section: { color: colors.ink, fontSize: 16, fontWeight: "800" },
  seeAll: { color: colors.primary, fontWeight: "700" },
  empty: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  doc: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    backgroundColor: colors.card,
    borderRadius: 16,
    padding: 12,
    borderWidth: 1,
    borderColor: colors.line,
  },
  docIcon: {
    width: 36,
    height: 36,
    borderRadius: 10,
    backgroundColor: "#F6F4FB",
    alignItems: "center",
    justifyContent: "center",
  },
  docName: { color: colors.ink, fontWeight: "700", fontSize: 15 },
  docMeta: { color: colors.muted, fontSize: 12, marginTop: 2 },
});
