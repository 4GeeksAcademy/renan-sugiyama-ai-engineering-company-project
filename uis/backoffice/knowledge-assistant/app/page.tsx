"use client";

import { FormEvent, useState } from "react";

export default function Home() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) return;

    setLoading(true);
    setAnswer("");
    setError("");

    try {
      const apiUrl =
        process.env.NEXT_PUBLIC_KNOWLEDGE_API_URL ?? "http://localhost:8006";
      const response = await fetch(`${apiUrl}/knowledge/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: trimmed }),
      });
      if (!response.ok)
        throw new Error("The knowledge service is unavailable.");
      const data = (await response.json()) as { answer: string };
      setAnswer(data.answer);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to answer the question.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="shell">
      <section className="assistant" aria-labelledby="title">
        <div className="eyebrow">Nexova Sales Knowledge</div>
        <h1 id="title">Knowledge assistant</h1>

        <form onSubmit={submit}>
          <label htmlFor="question">Prospect or client question</label>
          <textarea
            id="question"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask about service lines, pricing, delivery, or objections"
            disabled={loading}
          />
          <button type="submit" disabled={loading || !question.trim()}>
            {loading ? "Searching..." : "Ask Nexova"}
          </button>
        </form>

        {loading && (
          <p className="status" role="status">
            Generating a sourced answer...
          </p>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {answer && (
          <article className="answer" aria-live="polite">
            <h2>Answer</h2>
            <p>{answer}</p>
          </article>
        )}
      </section>
    </main>
  );
}
