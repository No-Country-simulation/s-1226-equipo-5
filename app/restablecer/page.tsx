import { AccountForm } from "@/components/account-form";

export default async function ResetPasswordPage({ searchParams }: { searchParams: Promise<{ token?: string }> }) {
  const { token } = await searchParams;
  return <AccountForm mode="reset" token={typeof token === "string" ? token : ""} />;
}
