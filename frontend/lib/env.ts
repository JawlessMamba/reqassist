import { z } from "zod";

const schema = z.object({
  supabaseUrl: z.url(),
  supabaseAnonKey: z.string().min(20, "NEXT_PUBLIC_SUPABASE_ANON_KEY is missing or still a placeholder"),
  apiUrl: z.url(),
});

export type PublicEnv = z.infer<typeof schema>;

let cached: PublicEnv | null = null;

/** Validated public settings. Read lazily so pages that need no backend (landing) still build without keys.
 * NEXT_PUBLIC_* values are inlined at build time, so they must be read with literal property access. */
export function publicEnv(): PublicEnv {
  if (cached) return cached;
  const parsed = schema.safeParse({
    supabaseUrl: process.env.NEXT_PUBLIC_SUPABASE_URL,
    supabaseAnonKey: process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY,
    apiUrl: process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000",
  });
  if (!parsed.success) {
    const problems = parsed.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join("; ");
    throw new Error(`Frontend configuration error (check frontend/.env.local): ${problems}`);
  }
  cached = parsed.data;
  return cached;
}

export function isConfigured(): boolean {
  try {
    publicEnv();
    return true;
  } catch {
    return false;
  }
}
