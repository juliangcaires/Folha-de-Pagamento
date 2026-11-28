import { useMutation, useQuery } from "@tanstack/react-query";
import { FlaskConical, Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { folhaApi, ResultadoSimulado, Simulacao as Resultado } from "../../api/folha";
import { useCompetencia } from "../../competencia/CompetenciaContext";
import { Drawer } from "../../components/Painel";
import { useToast } from "../../components/Toast";
import { Badge, Card } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { moeda, numero } from "../../utils/formatar";
import { MemoriaDeCalculo } from "./Memoria";

interface Extra { id_colaborador: string; id_rubrica: string; quantidade: string; valor: string }

export default function Simulacao({ aberto, onFechar }: { aberto: boolean; onFechar: () => void }) {
  const { ativa } = useCompetencia();
  const toast = useToast();
  const id = ativa?.id_competencia ?? 0;
  const opc = useQuery({ queryKey: ["competencia-opcoes", id], queryFn: () => folhaApi.opcoes(id), enabled: aberto && !!id });
  const [reajuste, setReajuste] = useState("5");
  const [todos, setTodos] = useState(true);
  const [escolhidos, setEscolhidos] = useState<number[]>([]);
  const [extras, setExtras] = useState<Extra[]>([]);
  const [res, setRes] = useState<Resultado | null>(null);
  const [sel, setSel] = useState<ResultadoSimulado | null>(null);
  useEffect(() => { if (!aberto) { setRes(null); setSel(null); } }, [aberto]);

  const rodar = useMutation({
    mutationFn: () => folhaApi.simular(id, {
      reajuste_percentual: reajuste === "" ? null : Number(reajuste.replace(",", ".")),
      colaboradores: todos ? [] : escolhidos,
      eventos_extras: extras.filter((e) => e.id_colaborador && e.id_rubrica).map((e) => ({
        id_colaborador: Number(e.id_colaborador), id_rubrica: Number(e.id_rubrica), quantidade: e.quantidade ? Number(e.quantidade) : null, valor: e.valor ? Number(e.valor) : null })),
    }),
    onSuccess: (r) => { setRes(r); setSel(null); },
    onError: (e) => toast.erro(mensagemErro(e)),
  });

  const setExtra = (i: number, campo: keyof Extra, v: string) => setExtras((l) => l.map((x, k) => (k === i ? { ...x, [campo]: v } : x)));

  return (
    <Drawer aberto={aberto} onFechar={onFechar} titulo="Simular folha" largura="max-w-3xl"
      subtitulo={`Cenário hipotético sobre ${ativa?.mes_ano ?? ""}. Nada é gravado: nem a folha oficial, nem o log.`}
      rodape={<><button className="btn-secundario" onClick={onFechar}>Encerrar simulação</button>
        <button className="btn-primario" disabled={rodar.isPending} onClick={() => rodar.mutate()}><FlaskConical className="h-4 w-4" /> {rodar.isPending ? "Simulando…" : "Simular"}</button></>}>
      <div className="space-y-5">
        <div>
          <label className="rotulo" htmlFor="reajuste">Reajuste salarial do cenário (%)</label>
          <input id="reajuste" className="input max-w-[180px]" inputMode="decimal" value={reajuste} onChange={(e) => setReajuste(e.target.value)} placeholder="Ex.: 5" />
        </div>
        <div>
          <p className="rotulo">Colaboradores no cenário</p>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-brand-600" checked={todos} onChange={(e) => setTodos(e.target.checked)} /> Todos os colaboradores da folha</label>
          {!todos && (
            <div className="mt-2 grid max-h-40 gap-1 overflow-y-auto rounded-lg border border-line p-3 sm:grid-cols-2">
              {opc.data?.colaboradores.map((c) => (
                <label key={c.id_colaborador} className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-brand-600" checked={escolhidos.includes(c.id_colaborador)}
                  onChange={(e) => setEscolhidos((l) => (e.target.checked ? [...l, c.id_colaborador] : l.filter((x) => x !== c.id_colaborador)))} /> {c.nome}</label>
              ))}
            </div>
          )}
        </div>
        <div>
          <div className="mb-1 flex items-center justify-between"><p className="rotulo mb-0">Eventos extras do cenário</p>
            <button className="btn-link" onClick={() => setExtras((l) => [...l, { id_colaborador: "", id_rubrica: "", quantidade: "", valor: "" }])}><Plus className="h-4 w-4" /> Adicionar</button></div>
          {extras.map((x, i) => (
            <div key={i} className="mb-2 grid grid-cols-[1.3fr_1.3fr_80px_90px_32px] gap-2">
              <select className="input" aria-label="Colaborador" value={x.id_colaborador} onChange={(e) => setExtra(i, "id_colaborador", e.target.value)}><option value="">Colaborador…</option>{opc.data?.colaboradores.map((c) => <option key={c.id_colaborador} value={c.id_colaborador}>{c.nome}</option>)}</select>
              <select className="input" aria-label="Rubrica" value={x.id_rubrica} onChange={(e) => setExtra(i, "id_rubrica", e.target.value)}><option value="">Rubrica…</option>{opc.data?.rubricas.map((r) => <option key={r.id_rubrica} value={r.id_rubrica}>{r.codigo} · {r.nome}</option>)}</select>
              <input className="input" aria-label="Quantidade" placeholder="Qtd" inputMode="decimal" value={x.quantidade} onChange={(e) => setExtra(i, "quantidade", e.target.value)} />
              <input className="input" aria-label="Valor" placeholder="R$" inputMode="decimal" value={x.valor} onChange={(e) => setExtra(i, "valor", e.target.value)} />
              <button aria-label="Remover evento" onClick={() => setExtras((l) => l.filter((_, k) => k !== i))} className="text-danger-fg"><Trash2 className="h-4 w-4" /></button>
            </div>
          ))}
        </div>

        {res && (
          <div className="space-y-4 border-t border-line pt-5">
            <div className="flex items-center gap-2 rounded-xl bg-info-bg px-4 py-3 text-sm text-info-fg" role="status"><Badge tom="info">Simulação</Badge> {res.mensagem}</div>
            <div className="grid gap-3 sm:grid-cols-3">
              {[["Líquido oficial", res.oficial ? moeda(res.oficial.total_liquido) : "—"], ["Líquido simulado", moeda(res.resumo.total_liquido)],
                ["Diferença", res.oficial ? moeda(res.resumo.total_liquido - res.oficial.total_liquido) : "—"]].map(([r, v]) => (
                <div key={r} className="rounded-xl border border-line p-4"><p className="sub">{r}</p><p className="mt-1 text-xl font-bold tabular-nums">{v}</p></div>
              ))}
            </div>
            <Card corpoClasse="p-0">
              <table className="w-full text-sm">
                <thead><tr><th className="th">Colaborador</th><th className="th text-right">Oficial</th><th className="th text-right">Simulado</th><th className="th text-right">Diferença</th></tr></thead>
                <tbody>
                  {res.resultados.map((r) => (
                    <tr key={r.id_colaborador} onClick={() => setSel(r)} className={`tr-linha cursor-pointer ${sel?.id_colaborador === r.id_colaborador ? "bg-info-bg/50" : ""}`}>
                      <td className="td font-medium">{r.nome}</td><td className="td text-right tabular-nums">{r.oficial ? numero(r.oficial.valor_liquido) : "—"}</td>
                      <td className="td text-right tabular-nums">{numero(r.valor_liquido)}</td>
                      <td className={`td text-right tabular-nums ${Number(r.variacao_liquido) > 0 ? "text-ok-fg" : Number(r.variacao_liquido) < 0 ? "text-danger-fg" : ""}`}>{r.variacao_liquido == null ? "—" : numero(r.variacao_liquido)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
            {res.resumo.inconsistencias.length > 0 && <ul className="list-disc pl-6 text-sm text-warn-fg">{res.resumo.inconsistencias.map((i, k) => <li key={k}>{i.colaborador}: {i.mensagem}</li>)}</ul>}
            {sel && <MemoriaDeCalculo h={{ ...sel, colaborador: { nome: sel.nome, matricula: null, cargo: "Simulação" }, competencia: ativa?.mes_ano ?? "" }} competencia={ativa?.mes_ano ?? ""} onFechar={() => setSel(null)} />}
          </div>
        )}
      </div>
    </Drawer>
  );
}
