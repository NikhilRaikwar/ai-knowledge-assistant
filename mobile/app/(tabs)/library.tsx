import Ionicons from "@expo/vector-icons/Ionicons";
import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useMemo, useState } from "react";
import { RefreshControl, ScrollView, StyleSheet, View } from "react-native";

import { FileArt, Leaves } from "@/components/Artwork";
import { DocumentCard, UploadBanner } from "@/components/Documents";
import { DocumentUpload } from "@/components/DocumentUpload";
import { Entrance, Touch } from "@/components/Motion";
import { AppBar, Badge, Button, Copy, EmptyState, Input, Notice, Rail, Screen, Sheet, Skeletons } from "@/components/ui";
import { getHealth, listDocuments } from "@/src/api";
import { colors, radius, shadow, space } from "@/src/theme";
import { useResource } from "@/src/useResource";

export default function LibraryScreen() {
  const { upload } = useLocalSearchParams<{ upload?: string }>();
  const library = useResource(listDocuments);
  const health = useResource(getHealth);
  const [showUpload, setShowUpload] = useState(false);
  const [showOptions, setShowOptions] = useState(false);
  const [query, setQuery] = useState("");
  const [format, setFormat] = useState<"All" | "PDF" | "TXT">("All");
  const [sort, setSort] = useState<"Recently added" | "Filename">("Recently added");
  const count = library.data?.length ?? 0;
  const visible = useMemo(() => (library.data ?? []).filter(({ filename }) =>
    filename.toLowerCase().includes(query.trim().toLowerCase()) && (format === "All" || filename.toLowerCase().endsWith("." + format.toLowerCase()))
  ).sort((a, b) => sort === "Filename" ? a.filename.localeCompare(b.filename) : b.uploaded_at.localeCompare(a.uploaded_at)), [library.data, query, format, sort]);

  useEffect(() => {
    if (upload === "1") { setShowUpload(true); router.setParams({ upload: "" }); }
  }, [upload]);

  const refresh = () => { void Promise.all([library.load(true), health.load(true)]); };
  return <Screen>
    <AppBar trailing={<Badge tone={health.error ? "danger" : "success"} icon={health.error ? "cloud-offline-outline" : "pulse-outline"}>{health.error ? "Offline" : health.data ? health.data.llm_mode === "heuristic" ? "Local mode" : "Connected" : "Connecting"}</Badge>} />
    <ScrollView showsVerticalScrollIndicator={false} refreshControl={<RefreshControl refreshing={library.refreshing || health.refreshing} onRefresh={refresh} tintColor={colors.green} />} keyboardShouldPersistTaps="handled">
      <Rail style={styles.content}>
        <Entrance style={styles.intro}>
          <View pointerEvents="none" style={styles.botanical}><Leaves /></View>
          <View style={styles.flex}><Copy variant="title" heading>Documents</Copy><Copy muted>Your library for grounded answers</Copy></View>
          {library.data !== null ? <Badge tone="primary" icon="layers-outline">{count + (count === 1 ? " document" : " documents")}</Badge> : null}
        </Entrance>
        {health.error ? <Notice title="Backend unavailable" message={health.error} action={{ label: "Reconnect", run: refresh }} /> : null}
        <Entrance delay={48}><UploadBanner onPress={() => setShowUpload(true)} /></Entrance>
        <Entrance delay={96} style={styles.row}>
          <View style={styles.search}>
            <Ionicons aria-hidden name="search-outline" size={21} color={colors.muted} />
            <Input accessibilityLabel="Search documents" placeholder="Search documents…" value={query} onChangeText={setQuery} style={styles.searchInput} returnKeyType="search" />
            {query ? <Touch accessibilityRole="button" accessibilityLabel="Clear search" onPress={() => setQuery("")} style={styles.clear}><Ionicons name="close-outline" size={20} color={colors.muted} /></Touch> : null}
          </View>
          <Button label="Filter and sort documents" icon="options-outline" iconOnly secondary style={styles.filter} onPress={() => setShowOptions(true)} />
        </Entrance>
        <View style={styles.row}>
          <Copy variant="heading" heading style={styles.flex}>Recent Documents</Copy>
          <Touch accessibilityRole="button" accessibilityLabel={"Sort by " + sort} onPress={() => setShowOptions(true)} style={styles.sort}>
            <Copy variant="caption" muted>{format !== "All" ? format + " · " : ""}{sort}</Copy>
            <Ionicons aria-hidden name="chevron-down" size={14} color={colors.green} />
          </Touch>
        </View>
        {library.loading && library.data === null ? <Skeletons label="Loading documents" /> : null}
        {library.error && !health.error ? <Notice title="Couldn’t load documents" message={library.error} action={{ label: "Try again", run: refresh }} /> : null}
        {!library.loading && !library.error && count === 0 ? <EmptyState icon="folder-open-outline" illustration={<FileArt />} title="Your library is empty" message="Upload a document to start asking questions." action={{ label: "Upload a document", run: () => setShowUpload(true) }} /> : null}
        {count > 0 && visible.length === 0 ? <EmptyState icon="search-outline" title="No matching documents" message="Try another filename or clear the format filter." action={{ label: "Clear filters", run: () => { setQuery(""); setFormat("All"); } }} /> : null}
        {visible.map((document, index) => <Entrance key={document.id} delay={Math.min(index, 4) * 48}><DocumentCard document={document} /></Entrance>)}
      </Rail>
    </ScrollView>
    {showUpload ? <DocumentUpload onClose={() => setShowUpload(false)} onIndexed={(document) => {
      library.setData((current) => [document, ...(current ?? []).filter((item) => item.filename !== document.filename)]);
      void Promise.all([library.load(), health.load()]);
    }} /> : null}
    {showOptions ? <Sheet visible title="Filter and sort" onClose={() => setShowOptions(false)}>
      <Copy variant="label">File type</Copy>
      <View style={styles.choices}>{(["All", "PDF", "TXT"] as const).map((item) => <Button key={item} label={item} lime={format === item} secondary={format !== item} icon={format === item ? "checkmark-outline" : undefined} onPress={() => setFormat(item)} />)}</View>
      <Copy variant="label">Sort by</Copy>
      <View style={styles.choices}>{(["Recently added", "Filename"] as const).map((item) => <Button key={item} label={item} lime={sort === item} secondary={sort !== item} icon={sort === item ? "checkmark-outline" : undefined} onPress={() => setSort(item)} />)}</View>
      <Button label="Done" onPress={() => setShowOptions(false)} />
    </Sheet> : null}
  </Screen>;
}

const styles = StyleSheet.create({
  content: { paddingTop: space.lg, paddingBottom: space.xxl, gap: space.md },
  intro: { minHeight: 82, backgroundColor: colors.background, flexDirection: "row", alignItems: "flex-start", gap: space.sm, paddingBottom: space.sm },
  botanical: { position: "absolute", width: 152, height: 104, top: -48, right: -12, opacity: .52 },
  flex: { flex: 1, minWidth: 0 },
  row: { flexDirection: "row", alignItems: "center", gap: space.sm, marginTop: space.xs },
  search: { flex: 1, minWidth: 0, flexDirection: "row", alignItems: "center", paddingLeft: space.md, borderRadius: radius.lg, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, ...shadow },
  searchInput: { flex: 1, minWidth: 0 },
  clear: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
  filter: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, ...shadow },
  sort: { flexDirection: "row", alignItems: "center", gap: space.xs, minHeight: 44 },
  choices: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
});
