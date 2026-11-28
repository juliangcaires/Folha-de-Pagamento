import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { authApi, Perfil, Sessao } from "../api/auth";
import { tokenStore } from "../api/http";

interface AuthCtx {
  usuario: Sessao | null;
  carregando: boolean;
  entrar: (login: string, senha: string) => Promise<Sessao>;
  sair: () => void;
}

const Ctx = createContext<AuthCtx | null>(null);

/** Página inicial de cada perfil. */
export function rotaInicial(perfil: Perfil): string {
  return perfil === "ANALISTA" ? "/" : perfil === "ADMINISTRADOR" ? "/admin/usuarios" : "/portal";
}

/** Volta para a página pedida antes do login só quando ela é da área do perfil que entrou.
 *  Evita, por exemplo, o administrador cair em "Meus dados" porque a aba guardou uma rota do portal de outra sessão. */
export function destinoAposLogin(perfil: Perfil, de?: string): string {
  if (!de || de === "/login") return rotaInicial(perfil);
  const area = perfil === "ADMINISTRADOR" ? de.startsWith("/admin") : perfil === "COLABORADOR" ? de.startsWith("/portal") : !de.startsWith("/admin");
  return area ? de : rotaInicial(perfil);
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Sessao | null>(null);
  const [carregando, setCarregando] = useState<boolean>(!!tokenStore.ler());

  const sair = useCallback(() => { tokenStore.limpar(); setUsuario(null); }, []);

  useEffect(() => {
    if (!tokenStore.ler()) return;
    authApi.me().then(setUsuario).catch(() => tokenStore.limpar()).finally(() => setCarregando(false));
  }, []);

  useEffect(() => {
    const h = () => setUsuario(null);
    window.addEventListener("nexo:sessao-expirada", h);
    return () => window.removeEventListener("nexo:sessao-expirada", h);
  }, []);

  const entrar = useCallback(async (login: string, senha: string) => {
    const r = await authApi.login(login, senha);
    tokenStore.gravar(r.token);
    setUsuario(r.usuario);
    return r.usuario;
  }, []);

  const valor = useMemo(() => ({ usuario, carregando, entrar, sair }), [usuario, carregando, entrar, sair]);
  return <Ctx.Provider value={valor}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthCtx {
  const c = useContext(Ctx);
  if (!c) throw new Error("useAuth fora do AuthProvider");
  return c;
}

/** Exige login. Com `perfis`, exige também um deles (senão volta à página inicial do perfil). */
export function Protegida({ perfis, portal, children }: { perfis?: Perfil[]; portal?: boolean; children: ReactNode }) {
  const { usuario, carregando } = useAuth();
  const loc = useLocation();
  if (carregando) return <div className="grid h-full place-items-center text-ink-muted">Carregando…</div>;
  if (!usuario) return <Navigate to="/login" replace state={{ de: loc.pathname }} />;
  if (portal && !usuario.id_colaborador) return <Navigate to={rotaInicial(usuario.perfil)} replace />;
  if (perfis && !perfis.includes(usuario.perfil)) return <Navigate to={rotaInicial(usuario.perfil)} replace />;
  return <>{children}</>;
}
