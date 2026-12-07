// Turns "...code 001671 [1]." into "...code 001671 [[1]](https://...)." so react-markdown renders
// each citation as a link, which AnswerContent then styles as a small numbered chip.
export const linkCitations = (text, citations = []) => {
  const byNumber = Object.fromEntries(citations.map((c) => [c.n, c.url]));
  return text.replace(/\[(\d+)\]/g, (match, n) => (byNumber[n] ? `[[${n}]](${byNumber[n]})` : match));
};

export const isCitationLabel = (children) => /^\[\d+\]$/.test(String(children));
