// Long CV lines are cut to fit a row, with an ellipsis.
export function clip(text: string, max = 110): string {
  return text.length > max ? `${text.slice(0, max).trimEnd()}…` : text;
}
