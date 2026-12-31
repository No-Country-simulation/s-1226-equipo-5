import { Login } from "@/components/dashboard";
import { RegionalProvider } from "@/components/regional";

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ logout?: string }> }) {
  const { logout } = await searchParams;
  return <RegionalProvider><Login logoutUnconfirmed={logout === "unconfirmed"} /></RegionalProvider>;
}
