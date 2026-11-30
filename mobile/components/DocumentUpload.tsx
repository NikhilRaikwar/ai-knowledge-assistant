import * as DocumentPicker from "expo-document-picker";
import { router } from "expo-router";
import { useRef, useState } from "react";
import { ActivityIndicator, Modal, ScrollView, StyleSheet, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import Animated, { ReduceMotion, useReducedMotion, ZoomIn } from "react-native-reanimated";

import { DocumentTypeIcon, FileArt, Leaves } from "@/components/Artwork";
import { Entrance, successFeedback } from "@/components/Motion";
import { Badge, Button, Card, Copy, Notice, Rail, Sheet } from "@/components/ui";
import { MAX_UPLOAD_BYTES, uploadDocument } from "@/src/api";
import type { PickedFile } from "@/src/api";
import { colors, radius, space } from "@/src/theme";
import type { DocumentInfo } from "@/src/types";

type Upload =
  | { step: "choose" | "picking" }
  | { step: "selected" | "indexing"; file: PickedFile }
  | { step: "uploading"; file: PickedFile; progress: number | null }
  | { step: "success"; file: PickedFile; document: DocumentInfo }
  | { step: "error"; message: string; file?: PickedFile };

export function DocumentUpload({ onClose, onIndexed }: { onClose: () => void; onIndexed: (document: DocumentInfo) => void }) {
  const [state, setState] = useState<Upload>({ step: "choose" });
  const active = useRef(false);
  const reduced = useReducedMotion();
  const busy = state.step === "uploading" || state.step === "indexing";

  async function pick() {
    if (active.current) return;
    active.current = true;
    setState({ step: "picking" });
    try {
      const result = await DocumentPicker.getDocumentAsync({
        type: ["application/pdf", "text/plain", ".pdf", ".txt"], copyToCacheDirectory: true, multiple: false,
      });
      const file = result.assets?.[0];
      if (result.canceled || !file) {
        setState({ step: "choose" });
        return;
      }
      if (file.file && file.uri.startsWith("blob:")) URL.revokeObjectURL(file.uri);
      if (!/\.(pdf|txt)$/i.test(file.name)) throw new Error("Choose a PDF or TXT file.");
      if ((file.size ?? file.file?.size ?? 0) > MAX_UPLOAD_BYTES) throw new Error("This file is over 10 MiB. Choose a smaller file.");
      setState({ step: "selected", file });
    } catch (error) {
      setState({ step: "error", message: error instanceof Error ? error.message : "The file picker couldn’t open." });
    } finally {
      active.current = false;
    }
  }

  async function start(file: PickedFile) {
    if (active.current) return;
    active.current = true;
    setState({ step: "uploading", file, progress: null });
    try {
      const document = await uploadDocument(file, {
        onProgress: (progress) => setState((current) => current.step === "uploading" ? { ...current, progress } : current),
        onTransferComplete: () => setState((current) => current.step === "uploading" ? { step: "indexing", file } : current),
      });
      setState({ step: "success", file, document });
      onIndexed(document);
      successFeedback();
    } catch (error) {
      setState({ step: "error", file, message: error instanceof Error ? error.message : "The document couldn’t be uploaded." });
    } finally {
      active.current = false;
    }
  }

  if (state.step === "choose" || state.step === "picking") return <Sheet visible title="Upload Document" onClose={() => { if (!active.current) onClose(); }}>
    <Entrance style={styles.center}>
      <FileArt size={164} />
      <Copy variant="heading" heading>Choose a Document</Copy>
      <Copy muted style={styles.centerText}>Add a PDF or TXT file up to 10 MiB to ask questions about it.</Copy>
    </Entrance>
    <Button secondary icon="folder-open-outline" label={state.step === "picking" ? "Choosing file…" : "From Files"} disabled={state.step === "picking"} onPress={() => void pick()} />
  </Sheet>;

  const file = "file" in state ? state.file : undefined;
  const isSuccess = state.step === "success";
  const percent = state.step === "uploading" && state.progress !== null ? Math.floor(state.progress * 100) : null;
  return <Modal visible animationType={reduced ? "none" : "slide"} onRequestClose={() => { if (!busy) onClose(); }}>
    <SafeAreaView style={styles.screen}>
      <ScrollView contentContainerStyle={styles.scroll} keyboardShouldPersistTaps="handled">
        <Rail style={styles.rail}>
          <View style={styles.header}>
            {!busy ? <Button label="Back to documents" icon="arrow-back-outline" iconOnly secondary onPress={onClose} /> : null}
            <Copy variant="heading" heading>Upload Document</Copy>
          </View>
          <Entrance key={state.step} style={styles.body}>
            <View style={styles.center}>
              {isSuccess ? <Animated.View entering={ZoomIn.duration(520).reduceMotion(ReduceMotion.System)}><FileArt kind="success" size={176} /></Animated.View> : <FileArt size={148} />}
              <Copy variant="title" heading style={styles.centerText}>
                {isSuccess ? "Document Indexed Successfully" : state.step === "selected" ? "Ready to upload" : state.step === "error" ? "Upload couldn’t finish" : state.step === "indexing" ? "Indexing document" : "Uploading document"}
              </Copy>
              {isSuccess ? <Copy muted style={styles.centerText}>Your document is ready. Ask Folio a question about its contents.</Copy> : null}
            </View>
            {file ? <Card elevated style={styles.file}>
              <DocumentTypeIcon filename={file.name} />
              <View style={styles.flex}><Copy variant="label">{file.name}</Copy><Copy muted variant="small">{[formatSize(file.size ?? file.file?.size), isSuccess ? state.document.chunk_count + (state.document.chunk_count === 1 ? " chunk" : " chunks") : null].filter(Boolean).join(" · ")}</Copy></View>
              {isSuccess ? <Badge icon="checkmark-circle" tone="success">Indexed</Badge> : null}
            </Card> : null}
            {busy ? <Card style={styles.progressCard}>
              <View style={styles.file}>
                <ActivityIndicator color={colors.green} />
                <View style={styles.flex}>
                  <Copy variant="label">{state.step === "uploading" ? "Sending your file" : "Preparing your document for search"}</Copy>
                  <Copy muted variant="small">{state.step === "uploading" ? "Keep this screen open while the file transfers." : "Folio is extracting text and indexing it. This can take a moment."}</Copy>
                </View>
                {percent !== null ? <Copy variant="caption">{percent + "%"}</Copy> : null}
              </View>
              {percent !== null ? <View accessibilityRole="progressbar" accessibilityLabel="File transfer" accessibilityValue={{ min: 0, max: 100, now: percent }} style={styles.track}>
                <View style={[styles.bar, { width: (percent + "%") as `${number}%` }]} />
              </View> : null}
            </Card> : null}
            {state.step === "selected" ? <>
              <Button label="Upload Document" icon="cloud-upload-outline" onPress={() => void start(state.file)} />
              <Button secondary label="Choose a different file" onPress={() => setState({ step: "choose" })} />
            </> : null}
            {state.step === "success" ? <>
              <Button label="Ask a Question" icon="sparkles-outline" onPress={() => { onClose(); router.navigate({ pathname: "/", params: { compose: "question" } }); }} />
              <Button secondary label="Upload Another" onPress={() => setState({ step: "choose" })} />
            </> : null}
            {state.step === "error" ? <>
              <Notice title="Couldn’t add the document" message={state.message} />
              {state.file ? <Button label="Retry upload" icon="refresh-outline" onPress={() => { if (state.file) void start(state.file); }} /> : null}
              <Button secondary label="Choose a file" onPress={() => setState({ step: "choose" })} />
            </> : null}
          </Entrance>
        </Rail>
      </ScrollView>
      <View pointerEvents="none" style={styles.decoration}><Leaves /></View>
    </SafeAreaView>
  </Modal>;
}

function formatSize(bytes?: number) {
  if (bytes === undefined) return "";
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + " KiB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MiB";
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  scroll: { flexGrow: 1 },
  rail: { paddingBottom: space.xxl },
  header: { flexDirection: "row", alignItems: "center", gap: space.md, minHeight: 66 },
  body: { gap: space.md, paddingTop: space.xl },
  center: { alignItems: "center", gap: space.sm, marginBottom: space.sm },
  centerText: { textAlign: "center" },
  flex: { flex: 1, minWidth: 0 },
  file: { flexDirection: "row", alignItems: "center", gap: space.md },
  progressCard: { gap: space.md },
  track: { height: 6, backgroundColor: colors.primarySoft, borderRadius: radius.pill, overflow: "hidden" },
  bar: { height: 6, backgroundColor: colors.green, borderRadius: radius.pill },
  decoration: { position: "absolute", bottom: 0, right: 0, width: 200, height: 126, opacity: .22, zIndex: -1 },
});
