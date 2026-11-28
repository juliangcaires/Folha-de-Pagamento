import { Loader2, LogIn } from "lucide-react";
import { FormEvent, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { destinoAposLogin, rotaInicial, useAuth } from "../../auth/AuthContext";
import { mensagemErro } from "../../components/form";

const DEMO = [
  ["admin", "admin123", "Administrador"],
  ["marina.costa", "analista123", "Analista de Folha de Pagamento"],
  ["bruno.martins", "colab123", "Colaborador"],
];

export default function Login() {
  const { usuario, entrar } = useAuth();
  const nav = useNavigate();
  const loc = useLocation() as { state?: { de?: string } };
  const [login, setLogin] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  if (usuario) return <Navigate to={rotaInicial(usuario.perfil)} replace />;

  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    if (!login.trim() || !senha) { setErro("Informe o login e a senha."); return; }
    setEnviando(true);
    setErro("");
    try {
      const u = await entrar(login.trim(), senha);
      nav(destinoAposLogin(u.perfil, loc.state?.de), { replace: true });
    } catch (e2) {
      setErro(mensagemErro(e2));
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="grid h-full lg:grid-cols-[1.1fr_1fr]">
      <div className="hidden flex-col justify-between bg-navy-900 p-12 text-white lg:flex">
        <div>
          <span className="text-5xl font-bold tracking-tight">nexo</span>
          <span className="ml-2 text-xs font-semibold uppercase tracking-wider text-slate-400">RH &amp; Folha</span>
        </div>
        <div>
          <h2 className="max-w-md text-3xl font-bold leading-snug">Cálculo seguro, menos digitação e menos correção.</h2>
          <p className="mt-4 max-w-md text-slate-300">Competência, lançamentos, motor de cálculo transparente, documentos e transmissões em um só lugar.</p>
        </div>
        <p className="text-xs text-slate-500">Projeto acadêmico · dados mockados · integrações simuladas</p>
      </div>
      <div className="grid place-items-center bg-surface p-6">
        <div className="w-full max-w-sm">
          <h1 className="text-2xl font-bold">Entrar</h1>
          <p className="mt-1 text-sm text-ink-muted">Use o seu login do sistema.</p>
          <form onSubmit={enviar} className="mt-6 space-y-4" noValidate>
            <div>
              <label htmlFor="login" className="rotulo">Login</label>
              <input id="login" className="input" autoComplete="username" autoFocus value={login} onChange={(e) => setLogin(e.target.value)} />
            </div>
            <div>
              <label htmlFor="senha" className="rotulo">Senha</label>
              <input id="senha" type="password" className="input" autoComplete="current-password" value={senha} onChange={(e) => setSenha(e.target.value)} />
            </div>
            {erro && <p role="alert" className="rounded-lg bg-danger-bg px-3 py-2 text-sm text-danger-fg">{erro}</p>}
            <button type="submit" className="btn-primario w-full" disabled={enviando}>
              {enviando ? <Loader2 className="h-4 w-4 animate-spin" /> : <LogIn className="h-4 w-4" />} Entrar
            </button>
          </form>
          <div className="mt-8 rounded-xl border border-dashed border-line p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Acessos de demonstração</p>
            <ul className="mt-2 space-y-1.5 text-sm">
              {DEMO.map(([l, s, p]) => (
                <li key={l}>
                  <button type="button" onClick={() => { setLogin(l); setSenha(s); }} className="text-left hover:text-brand-700">
                    <b>{l}</b> <span className="text-ink-muted">· {p}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
