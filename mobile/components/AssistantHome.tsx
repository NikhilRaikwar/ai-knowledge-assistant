import Ionicons from "@expo/vector-icons/Ionicons";
import { router } from "expo-router";
import { StyleSheet, View, useWindowDimensions } from "react-native";

import { Landscape } from "@/components/Artwork";
import { DocumentCard, UploadBanner } from "@/components/Documents";
import { Entrance, Touch } from "@/components/Motion";
import { Copy, Glyph, Rail, Skeletons } from "@/components/ui";
import type { IconName, Tone } from "@/components/ui";
import { listDocuments } from "@/src/api";
import { colors, radius, shadow, space } from "@/src/theme";
import { useResource } from "@/src/useResource";

export const prompts = {
  policy: "What is our company's annual leave policy?",
  task: "Create a task to review the annual leave policy tomorrow.",
  clock: "What is the current date and time?",
};

export function openUpload() { router.navigate({ pathname: "/library", params: { upload: "1" } }); }

export function AssistantHome({ onCompose, onClock }: { onCompose: (text?: string) => void; onClock: () => void }) {
  const { width } = useWindowDimensions();
  const documents = useResource(listDocuments);
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good Morning" : hour < 18 ? "Good Afternoon" : "Good Evening";
  const quick: { lines: string; label: string; icon: IconName; run: () => void }[] = [
    { lines: "Ask from\nDocuments", label: "Ask from Documents", icon: "document-text-outline", run: () => onCompose() },
    { lines: "Create\na Task", label: "Create a Task", icon: "calendar-outline", run: () => onCompose("Create a task to ") },
    { lines: "Get\nDate & Time", label: "Get Date & Time", icon: "time-outline", run: onClock },
  ];
  const suggestions: { text: string; icon: IconName; tone: Tone }[] = [
    { text: prompts.policy, icon: "document-text-outline", tone: "primary" },
    { text: prompts.task, icon: "calendar-outline", tone: "neutral" },
    { text: prompts.clock, icon: "time-outline", tone: "amber" },
  ];
  return <View style={styles.page}>
    <View style={styles.hero}>
      <Landscape />
      <Rail style={styles.heroRail}>
        <Entrance style={styles.heroText}>
          <Copy variant="title" heading style={width <= 360 ? styles.smallTitle : undefined}>{greeting}</Copy>
          <Copy style={styles.lead}>Ask questions from your documents, create tasks, or check the current time.</Copy>
        </Entrance>
        <View style={styles.actions}>
          {quick.map((item, index) => <Entrance key={item.label} delay={60 + index * 48} style={styles.actionWrap}>
            <Touch feedback accessibilityRole="button" accessibilityLabel={item.label} style={styles.action} onPress={item.run}>
              <Ionicons aria-hidden name={item.icon} size={24} color={colors.primaryInk} />
              <Copy variant="label" style={[styles.actionLabel, width <= 360 && styles.compactLabel]}>{item.lines}</Copy>
            </Touch>
          </Entrance>)}
        </View>
      </Rail>
    </View>

    <Rail style={styles.body}>
      <Entrance delay={120}><UploadBanner home onPress={openUpload} /></Entrance>
      <Entrance delay={156} style={styles.section}>
        <Copy variant="heading" heading>Try asking</Copy>
        {suggestions.map((item) => <Touch key={item.text} feedback accessibilityRole="button" accessibilityLabel={item.text} onPress={() => onCompose(item.text)} style={styles.prompt}>
          <Glyph icon={item.icon} tone={item.tone} size={32} />
          <Copy variant="small" style={styles.flex}>{item.text}</Copy>
          <Ionicons aria-hidden name="chevron-forward" size={16} color={colors.green} />
        </Touch>)}
      </Entrance>
      <Entrance delay={204} style={styles.section}>
        <View style={styles.docTitle}>
          <Copy variant="heading" heading style={styles.flex}>Your Documents</Copy>
          <Touch accessibilityRole="button" accessibilityLabel="View document library" style={styles.viewAll} onPress={() => router.navigate("/library")}>
            <Copy variant="caption" style={styles.link}>{documents.data ? documents.data.length + (documents.data.length === 1 ? " file" : " files") : "View Library"}</Copy>
            <Ionicons aria-hidden name="arrow-forward-outline" size={16} color={colors.green} />
          </Touch>
        </View>
        {documents.loading ? <Skeletons label="Loading recent documents" /> : null}
        {documents.error ? <Copy muted variant="small">The library couldn’t load. Open Library to reconnect.</Copy> : null}
        {documents.data?.length === 0 ? <Copy muted variant="small">Your uploaded documents will appear here.</Copy> : null}
        <View style={[styles.docs, width <= 360 && styles.docsStack]}>
          {documents.data?.slice(0, 2).map((document) => <View style={styles.document} key={document.id}><DocumentCard document={document} compact /></View>)}
        </View>
      </Entrance>
    </Rail>
  </View>;
}

const styles = StyleSheet.create({
  page: { gap: space.lg, paddingBottom: space.xl },
  hero: { position: "relative", overflow: "hidden" },
  heroRail: { paddingTop: space.xl, gap: space.lg, paddingBottom: space.sm },
  heroText: { minHeight: 111, gap: space.sm },
  smallTitle: { fontSize: 30, lineHeight: 36 },
  lead: { maxWidth: 295, color: colors.primaryInk },
  actions: { flexDirection: "row", gap: space.sm },
  actionWrap: { flex: 1, minWidth: 0 },
  action: { backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: radius.lg, flex: 1, minHeight: 92, paddingHorizontal: space.xs, paddingVertical: space.md, alignItems: "center", justifyContent: "center", gap: space.sm, ...shadow },
  actionLabel: { textAlign: "center", fontSize: 14, lineHeight: 18, color: colors.primaryInk },
  compactLabel: { fontSize: 13, lineHeight: 17 },
  body: { gap: space.xl },
  section: { gap: space.sm },
  prompt: { minHeight: 48, flexDirection: "row", alignItems: "center", gap: space.sm, paddingHorizontal: space.sm, paddingVertical: space.xs, borderRadius: radius.pill, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1 },
  flex: { flex: 1, minWidth: 0 },
  docTitle: { flexDirection: "row", alignItems: "center", gap: space.sm },
  viewAll: { flexDirection: "row", alignItems: "center", gap: space.xs, minHeight: 44 },
  link: { color: colors.green },
  docs: { flexDirection: "row", gap: space.sm },
  docsStack: { flexDirection: "column" },
  document: { flex: 1, minWidth: 0 },
});
