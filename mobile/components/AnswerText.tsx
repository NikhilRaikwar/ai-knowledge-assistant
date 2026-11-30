import { StyleSheet, Text, View } from "react-native";

import { Copy } from "@/components/ui";
import { colors, fonts, radius, space } from "@/src/theme";

const INLINE = /(`[^`\n]+`|\*\*[^*\n]+\*\*|__[^_\n]+__|\*[^*\n]+\*|\[[^\]\n]+\]\(https?:\/\/[^\s)]+\))/g;

function inline(text: string) {
  return text.split(INLINE).map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**") || part.startsWith("__") && part.endsWith("__")) {
      return <Text key={index} style={styles.bold}>{part.slice(2, -2)}</Text>;
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) return <Text key={index} style={styles.italic}>{part.slice(1, -1)}</Text>;
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) return <Text key={index} style={styles.code}>{part.slice(1, -1)}</Text>;
    const link = /^\[([^\]]+)\]\(https?:\/\/[^\s)]+\)$/.exec(part);
    return link ? link[1] : part;
  });
}

export function AnswerText({ text }: { text: string }) {
  const blocks = text.trim().split(/(```[\s\S]*?```|\n[ \t]*\n)/).filter((block) => block.trim());
  return <View style={styles.blocks}>
    {blocks.map((block, index) => {
      if (block.startsWith("```") && block.endsWith("```")) {
        return <Copy key={index} style={styles.codeBlock}>{block.slice(3, -3).replace(/^[\w-]*\n/, "").trimEnd()}</Copy>;
      }
      return <View key={index} style={styles.lines}>
        {block.trim().split("\n").map((line, lineIndex) => {
          const heading = /^#{1,6}\s+(.+)/.exec(line);
          const bullet = /^\s*([-+*]|\d+\.)\s+(.+)/.exec(line);
          const quote = /^>\s?(.*)/.exec(line);
          if (heading) return <Copy key={lineIndex} variant="label" heading>{inline(heading[1])}</Copy>;
          if (bullet) return <View key={lineIndex} style={styles.row}><Copy style={styles.bullet}>{/^\d/.test(bullet[1]) ? bullet[1] : "•"}</Copy><Copy variant="reading" style={styles.flex}>{inline(bullet[2])}</Copy></View>;
          if (quote) return <Copy key={lineIndex} variant="reading" style={styles.quote}>{inline(quote[1])}</Copy>;
          return <Copy key={lineIndex} variant="reading">{inline(line)}</Copy>;
        })}
      </View>;
    })}
  </View>;
}

const styles = StyleSheet.create({
  blocks: { gap: space.md },
  lines: { gap: space.xs },
  row: { flexDirection: "row", gap: space.sm },
  flex: { flex: 1, minWidth: 0 },
  bullet: { minWidth: 14, color: colors.primaryInk },
  bold: { fontFamily: fonts.readingBold },
  italic: { fontStyle: "italic" },
  code: { backgroundColor: colors.primarySoft, color: colors.primaryInk },
  codeBlock: { padding: space.sm, borderRadius: radius.sm, backgroundColor: colors.background },
  quote: { borderLeftWidth: 2, borderLeftColor: colors.primary, paddingLeft: space.sm, color: colors.muted },
});
