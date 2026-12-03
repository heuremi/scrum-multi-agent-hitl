export type AskedPair = { question: string; answer: string }

const PAIR = /^Q: ([\s\S]*?)\nA: ([\s\S]*)$/

/** The questions and answers of an answer given with options, as the API writes it ("Q: …\nA: …", one block each); null for an answer given as text. */
export function askedPairs(text: string): AskedPair[] | null {
  if (!text.startsWith('Q: ')) {
    return null
  }
  const pairs: AskedPair[] = []
  for (const block of text.split(/\n\n(?=Q: )/)) {
    const match = PAIR.exec(block)
    if (!match) {
      return null
    }
    pairs.push({ question: match[1], answer: match[2] })
  }
  return pairs
}
