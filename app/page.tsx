import { Dashboard } from "@/components/dashboard";
import { getRole } from "./session";

export default async function Home() {
  const role = await getRole();
  return <Dashboard role={role} />;
}
