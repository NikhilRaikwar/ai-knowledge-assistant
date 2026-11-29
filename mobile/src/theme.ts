export const colors = {
  background: "#F3F6F4",
  ink: "#14221C",
  muted: "#5E6F66",
  card: "#FFFFFF",
  line: "#E1E8E4",
  primary: "#0E6B4F",
  primarySoft: "#E5F4EE",
  userBubble: "#0E6B4F",
  tool: "#C46B2C",
  toolSoft: "#F8EDE3",
  direct: "#3D5A80",
  directSoft: "#E7EEF5",
  danger: "#9B3A3A",
  dangerSoft: "#F8E8E8",
};

export const routeMeta = {
  rag: { label: "Documents", color: colors.primary, soft: colors.primarySoft },
  tool: { label: "Tool", color: colors.tool, soft: colors.toolSoft },
  direct: { label: "Direct", color: colors.direct, soft: colors.directSoft },
} as const;
