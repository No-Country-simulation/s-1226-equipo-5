import { AccountForm } from "@/components/account-form";

export default async function ResetPage({ searchParams }: { searchParams: Promise<{ token?: string | string[] }> }) {
  const { token } = await searchParams;
  return <AccountForm mode="reset" token={typeof token === "string" ? token : ""} backend />;
}
