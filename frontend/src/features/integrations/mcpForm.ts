/** The parts of the Add MCP server form that hold what the user entered. */
export interface McpFormDraft {
  name: string;
  args: string;
  url: string;
  envKey: string;
  envVal: string;
  headerKey: string;
  headerVal: string;
  envVars: Record<string, string>;
  headers: Record<string, string>;
}

/** True when closing the Add MCP server form would discard something the user entered. */
export function isMcpFormDirty(draft: McpFormDraft): boolean {
  const { name, args, url, envKey, envVal, headerKey, headerVal } = draft;
  const hasTypedText = name + args + url + envKey + envVal + headerKey + headerVal !== '';
  return (
    hasTypedText || Object.keys(draft.envVars).length > 0 || Object.keys(draft.headers).length > 0
  );
}
