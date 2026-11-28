"""Relatórios gerenciais (competência calculada) e exportação."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select

from common.auth import Contexto, exige_perfil
from common.erros import ErroNegocio, ErroValidacao, NaoEncontrado
from common.modelos import Cargo, Competencia, Holerite, Relatorio, linha_para_dict

from .. import relatorios as r

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")


class RelatorioIn(BaseModel):
    id_competencia: int
    tipo: str
    id_cargo: int | None = None
    departamento: str | None = None


def _comp(ctx: Contexto, id_: int) -> Competencia:
    c = ctx.sessao.get(Competencia, id_)
    if c is None:
        raise NaoEncontrado("Competência não encontrada.")
    return c


@router.get("/relatorios/tipos")
def tipos(ctx: Contexto = Depends(ANALISTA)):
    deptos = [d for d in ctx.sessao.scalars(select(Cargo.departamento).distinct().where(Cargo.departamento.is_not(None)).order_by(Cargo.departamento))]
    cargos = [{"id_cargo": c.id_cargo, "nome_cargo": c.nome_cargo} for c in ctx.sessao.scalars(select(Cargo).order_by(Cargo.nome_cargo))]
    return {"tipos": [{"valor": k, "rotulo": v} for k, v in r.TIPOS.items()], "formatos": list(r.FORMATOS), "departamentos": deptos, "cargos": cargos}


@router.get("/relatorios")
def historico(id_competencia: int, ctx: Contexto = Depends(ANALISTA)):
    _comp(ctx, id_competencia)
    q = select(Relatorio).where(Relatorio.id_competencia == id_competencia).order_by(Relatorio.id_relatorio.desc())
    return [{**linha_para_dict(x), "titulo": r.TIPOS.get(x.tipo, x.tipo)} for x in ctx.sessao.scalars(q)]


@router.post("/relatorios", status_code=201)
def gerar(d: RelatorioIn, ctx: Contexto = Depends(ANALISTA)):
    comp = _comp(ctx, d.id_competencia)
    if not ctx.sessao.scalar(select(Holerite.id_holerite).where(Holerite.id_competencia == comp.id_competencia).limit(1)):
        raise ErroNegocio("Os relatórios consideram apenas competências calculadas. Calcule a folha primeiro.", codigo="competencia_nao_calculada")
    ds = r.gerar_dataset(ctx.sessao, comp, d.tipo, d.id_cargo, d.departamento)
    if ds["vazio"]:
        return {**ds, "id_relatorio": None}
    rel = Relatorio(id_competencia=comp.id_competencia, tipo=d.tipo, periodo=comp.mes_ano, formato_exportacao=None)
    ctx.sessao.add(rel)
    ctx.sessao.flush()
    ctx.log("Gerar relatórios gerenciais", f"Gerou o relatório '{r.TIPOS[d.tipo]}' da competência {comp.mes_ano}", None, linha_para_dict(rel))
    ctx.commit()
    return {**ds, "id_relatorio": rel.id_relatorio}


@router.get("/relatorios/{id_relatorio}/exportar")
def exportar(id_relatorio: int, formato: str, id_cargo: int | None = None, departamento: str | None = None, ctx: Contexto = Depends(ANALISTA)):
    fmt = formato.upper()
    if fmt not in r.EXPORTADORES:
        raise ErroValidacao("Formato não suportado. Use PDF, XLSX, CSV ou JSON.", campos={"formato": "Formato não suportado."})
    rel = ctx.sessao.get(Relatorio, id_relatorio)
    if rel is None:
        raise NaoEncontrado("Relatório não encontrado.")
    comp = ctx.sessao.get(Competencia, rel.id_competencia)
    ds = r.gerar_dataset(ctx.sessao, comp, rel.tipo, id_cargo, departamento)
    func, mime, ext = r.EXPORTADORES[fmt]
    antes = linha_para_dict(rel)
    rel.formato_exportacao = fmt
    ctx.sessao.flush()
    ctx.log("Exportar relatório", f"Exportou '{r.TIPOS[rel.tipo]}' ({comp.mes_ano}) em {fmt}", antes, linha_para_dict(rel))
    ctx.commit()
    nome = f"{rel.tipo.lower()}_{comp.mes_ano.replace('/', '-')}.{ext}"
    return Response(func(ds), media_type=mime, headers={"Content-Disposition": f'attachment; filename="{nome}"'})
