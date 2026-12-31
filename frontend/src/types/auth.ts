export type LoginCredentials = { email: string; password: string };

export type BackendUser = {
  id: number;
  email: string;
  role: "Administrador financiero" | "Analista de operaciones";
  is_active: boolean;
};

export type BackendProfile = BackendUser & { full_name: string };
export type BackendSession = { token: string; user: BackendUser; expiresAt: number };
