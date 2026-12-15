import { randomBytes, scryptSync, timingSafeEqual } from "node:crypto";
import { readFile, mkdir, rename, writeFile } from "node:fs/promises";
import { join } from "node:path";

type Account = { name: string; password: string; reset?: { hash: string; expires: number } };
type Accounts = Record<string, Account>;
const directory = join(process.cwd(), ".local-data");
const file = join(directory, "accounts.json");
let queue: Promise<unknown> = Promise.resolve();

export async function readAccounts(): Promise<Accounts> {
  try {
    return JSON.parse(await readFile(file, "utf8")) as Accounts;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return {};
    throw error;
  }
}

export function updateAccounts<T>(update: (accounts: Accounts) => { result: T; changed: boolean }): Promise<T> {
  const task = queue.then(async () => {
    const accounts = await readAccounts();
    const { result, changed } = update(accounts);
    if (changed) {
      await mkdir(directory, { recursive: true });
      const temporary = join(directory, `accounts-${randomBytes(8).toString("hex")}.tmp`);
      await writeFile(temporary, JSON.stringify(accounts), { mode: 0o600 });
      await rename(temporary, file);
    }
    return result;
  });
  queue = task.catch(() => undefined);
  return task;
}

export function hashPassword(password: string) {
  const salt = randomBytes(16).toString("hex");
  return `${salt}:${scryptSync(password, salt, 64).toString("hex")}`;
}

export function verifyPassword(password: string, stored: string) {
  const [salt, hash] = stored.split(":");
  return timingSafeEqual(scryptSync(password, salt, 64), Buffer.from(hash, "hex"));
}
