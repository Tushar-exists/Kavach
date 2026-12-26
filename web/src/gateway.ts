/** One line of the gateway's log. It never holds message text. */
export interface Event {
  time: string;
  agent: string;
  key?: string;
  model: string;
  action: string;
  tools?: { name: string; decision: string; reason: string }[];
  masked?: Record<string, number>;
  previous: string;
}

export async function readActivity(url: string, key: string): Promise<Event[]> {
  let answer: Response;
  try {
    answer = await fetch(`${url.trim().replace(/\/+$/, "")}/activity`, { headers: key ? { "x-kavach-key": key } : {} });
  } catch {
    throw new Error("Kavach isn't answering there. Is it running?");
  }
  if (answer.status === 401) throw new Error("That key doesn't work.");
  if (!answer.ok) throw new Error(`Kavach answered with an error (${answer.status}).`);
  return ((await answer.json()) as { events: Event[] }).events;
}
