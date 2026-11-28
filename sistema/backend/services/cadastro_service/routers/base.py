"""Cadastros-base: empresa, cargo, convenção coletiva, rubrica, benefício e tabelas legais."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select

from common.auth import Contexto, exige_perfil
from common.erros import Conflito, ErroNegocio, NaoEncontrado
from common.modelos import (Beneficio, Cargo, Colaborador, ColaboradorBeneficio, ConvencaoColetiva, Empresa, Rubrica, TabelaLegal,
                            linha_para_dict)
from common.paginacao import Pagina
from common.tempo import hoje

from ..schemas.cadastro import (CATEGORIAS, ROTULO_AFASTAMENTO, TIPOS_AFASTAMENTO, BeneficioIn, CargoIn, ConvencaoIn, EmpresaIn, RubricaIn,
                                TabelaLegalIn)
from ..util import exigir, gravar_alteracao, gravar_novo, sobrepoe

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")


def _dict(o) -> dict:
    return linha_para_dict(o)


# ------------------------------------------------------------------------------------- opções
@router.get("/opcoes")
def opcoes(ctx: Contexto = Depends(ANALISTA)):
    """Listas usadas pelos formulários (somente registros ativos)."""
    s = ctx.sessao
    return {
        "empresas": [_dict(e) for e in s.scalars(select(Empresa).where(Empresa.ativo.is_(True)).order_by(Empresa.nome_empresa))],
        "cargos": [_dict(c) for c in s.scalars(select(Cargo).where(Cargo.ativo.is_(True)).order_by(Cargo.nome_cargo))],
        "convencoes": [_dict(c) for c in s.scalars(select(ConvencaoColetiva).where(ConvencaoColetiva.ativo.is_(True))
                                                    .order_by(ConvencaoColetiva.vigencia_inicio.desc()))],
        "beneficios": [_dict(b) for b in s.scalars(select(Beneficio).where(Beneficio.ativo.is_(True)).order_by(Beneficio.nome))],
        "categorias": CATEGORIAS,
        "tipos_afastamento": [{"valor": t, "rotulo": ROTULO_AFASTAMENTO[t]} for t in TIPOS_AFASTAMENTO],
    }


# ------------------------------------------------------------------------------------ empresas
F_EMP = "Manter Empresa/Categoria"


@router.get("/empresas")
def listar_empresas(busca: str | None = None, ativo: bool | None = None, pag: Pagina = Depends(), ctx: Contexto = Depends(ANALISTA)):
    q = select(Empresa).order_by(Empresa.nome_empresa)
    if busca:
        q = q.where(or_(Empresa.nome_empresa.like(f"%{busca}%"), Empresa.cnpj.like(f"%{busca}%")))
    if ativo is not None:
        q = q.where(Empresa.ativo == ativo)
    return pag.aplicar(ctx.sessao, q, lambda e: _dict(e))


@router.get("/empresas/{id_}")
def obter_empresa(id_: int, ctx: Contexto = Depends(ANALISTA)):
    return _dict(exigir(ctx, Empresa, id_, "Empresa"))


@router.post("/empresas", status_code=201)
def criar_empresa(d: EmpresaIn, ctx: Contexto = Depends(ANALISTA)):
    e = Empresa(cnpj=d.cnpj, nome_empresa=d.nome_empresa, categoria=d.categoria, ativo=d.ativo)
    res = gravar_novo_com_rubricas(ctx, e, d)
    return res


def gravar_novo_com_rubricas(ctx: Contexto, e: Empresa, d: EmpresaIn) -> dict:
    ctx.sessao.add(e)
    ctx.sessao.flush()
    copiadas = 0
    if d.copiar_rubricas_de:
        origem = exigir(ctx, Empresa, d.copiar_rubricas_de, "Empresa de origem das rubricas")
        for r in ctx.sessao.scalars(select(Rubrica).where(Rubrica.id_empresa == origem.id_empresa)):
            ctx.sessao.add(Rubrica(id_empresa=e.id_empresa, codigo=r.codigo, nome_rubrica=r.nome_rubrica, natureza=r.natureza,
                                   regra_calculo=r.regra_calculo, incide_inss=r.incide_inss, incide_irrf=r.incide_irrf,
                                   incide_fgts=r.incide_fgts, conta_contabil=r.conta_contabil, ativa=r.ativa))
            copiadas += 1
    dados = _dict(e)
    ctx.log(F_EMP, f"Incluiu a empresa '{e.nome_empresa}'" + (f" (com {copiadas} rubricas copiadas)" if copiadas else ""), None,
            {**dados, "rubricas_copiadas": copiadas})
    ctx.commit()
    return {**dados, "rubricas_copiadas": copiadas}


@router.put("/empresas/{id_}")
def alterar_empresa(id_: int, d: EmpresaIn, ctx: Contexto = Depends(ANALISTA)):
    e = exigir(ctx, Empresa, id_, "Empresa")
    if not d.ativo and e.ativo:
        _bloquear_se_ativos(ctx, e)
    return gravar_alteracao(ctx, e, {"cnpj": d.cnpj, "nome_empresa": d.nome_empresa, "categoria": d.categoria, "ativo": d.ativo},
                            F_EMP, f"Alterou a empresa '{d.nome_empresa}'")


def _bloquear_se_ativos(ctx: Contexto, e: Empresa) -> None:
    n = ctx.sessao.scalar(select(func.count()).select_from(Colaborador).where(Colaborador.id_empresa == e.id_empresa,
                                                                              Colaborador.situacao == "ATIVO"))
    if n:
        raise ErroNegocio(f"A empresa possui {n} colaborador(es) ativo(s) e não pode ser inativada.")


@router.post("/empresas/{id_}/inativar")
def inativar_empresa(id_: int, ctx: Contexto = Depends(ANALISTA)):
    e = exigir(ctx, Empresa, id_, "Empresa")
    _bloquear_se_ativos(ctx, e)
    return gravar_alteracao(ctx, e, {"ativo": False}, F_EMP, f"Inativou a empresa '{e.nome_empresa}'")


@router.post("/empresas/{id_}/ativar")
def ativar_empresa(id_: int, ctx: Contexto = Depends(ANALISTA)):
    e = exigir(ctx, Empresa, id_, "Empresa")
    return gravar_alteracao(ctx, e, {"ativo": True}, F_EMP, f"Reativou a empresa '{e.nome_empresa}'")


# -------------------------------------------------------------------------------------- cargos
F_CARGO = "Manter Cargo"


@router.get("/cargos")
def listar_cargos(busca: str | None = None, ativo: bool | None = None, pag: Pagina = Depends(), ctx: Contexto = Depends(ANALISTA)):
    q = select(Cargo, func.count(Colaborador.id_colaborador)).join(Colaborador, Colaborador.id_cargo == Cargo.id_cargo, isouter=True) \
        .group_by(Cargo.id_cargo).order_by(Cargo.nome_cargo)
    if busca:
        q = q.where(or_(Cargo.nome_cargo.like(f"%{busca}%"), Cargo.codigo.like(f"%{busca}%"), Cargo.departamento.like(f"%{busca}%")))
    if ativo is not None:
        q = q.where(Cargo.ativo == ativo)
    return pag.aplicar(ctx.sessao, q, lambda c, n: {**_dict(c), "colaboradores": n})


@router.get("/cargos/{id_}")
def obter_cargo(id_: int, ctx: Contexto = Depends(ANALISTA)):
    return _dict(exigir(ctx, Cargo, id_, "Cargo"))


@router.post("/cargos", status_code=201)
def criar_cargo(d: CargoIn, ctx: Contexto = Depends(ANALISTA)):
    return gravar_novo(ctx, Cargo(**d.model_dump()), F_CARGO, f"Incluiu o cargo '{d.codigo} - {d.nome_cargo}'")


@router.put("/cargos/{id_}")
def alterar_cargo(id_: int, d: CargoIn, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, Cargo, id_, "Cargo")
    return gravar_alteracao(ctx, c, d.model_dump(), F_CARGO, f"Alterou o cargo '{d.codigo} - {d.nome_cargo}'")


@router.post("/cargos/{id_}/inativar")
def inativar_cargo(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, Cargo, id_, "Cargo")
    return gravar_alteracao(ctx, c, {"ativo": False}, F_CARGO, f"Inativou o cargo '{c.codigo} - {c.nome_cargo}'")


@router.post("/cargos/{id_}/ativar")
def ativar_cargo(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, Cargo, id_, "Cargo")
    return gravar_alteracao(ctx, c, {"ativo": True}, F_CARGO, f"Reativou o cargo '{c.codigo} - {c.nome_cargo}'")


# ------------------------------------------------------------------------ convenções coletivas
F_CCT = "Manter Convenção Coletiva"


def _checar_vigencia(ctx: Contexto, d: ConvencaoIn, ignorar: int | None = None) -> None:
    """Vigências da mesma categoria (aqui: mesmo sindicato) não podem se sobrepor."""
    q = select(ConvencaoColetiva).where(ConvencaoColetiva.sindicato == d.sindicato, ConvencaoColetiva.ativo.is_(True))
    for o in ctx.sessao.scalars(q):
        if o.id_cct != ignorar and sobrepoe(d.vigencia_inicio, d.vigencia_fim, o.vigencia_inicio, o.vigencia_fim):
            raise Conflito(f"A vigência se sobrepõe à convenção de {o.vigencia_inicio:%d/%m/%Y} a {o.vigencia_fim:%d/%m/%Y} do mesmo sindicato.",
                           campos={"vigencia_inicio": "Vigência sobreposta a outra convenção do mesmo sindicato."},
                           codigo="vigencia_sobreposta")


@router.get("/convencoes")
def listar_convencoes(busca: str | None = None, ativo: bool | None = None, pag: Pagina = Depends(), ctx: Contexto = Depends(ANALISTA)):
    q = select(ConvencaoColetiva).order_by(ConvencaoColetiva.vigencia_inicio.desc())
    if busca:
        q = q.where(ConvencaoColetiva.sindicato.like(f"%{busca}%"))
    if ativo is not None:
        q = q.where(ConvencaoColetiva.ativo == ativo)
    return pag.aplicar(ctx.sessao, q, lambda c: _dict(c))


@router.get("/convencoes/{id_}")
def obter_convencao(id_: int, ctx: Contexto = Depends(ANALISTA)):
    return _dict(exigir(ctx, ConvencaoColetiva, id_, "Convenção coletiva"))


@router.post("/convencoes", status_code=201)
def criar_convencao(d: ConvencaoIn, ctx: Contexto = Depends(ANALISTA)):
    if d.ativo:
        _checar_vigencia(ctx, d)
    return gravar_novo(ctx, ConvencaoColetiva(**d.model_dump()), F_CCT, f"Incluiu a convenção '{d.sindicato}' ({d.vigencia_inicio:%d/%m/%Y} a {d.vigencia_fim:%d/%m/%Y})")


@router.put("/convencoes/{id_}")
def alterar_convencao(id_: int, d: ConvencaoIn, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, ConvencaoColetiva, id_, "Convenção coletiva")
    if d.ativo:
        _checar_vigencia(ctx, d, ignorar=id_)
    return gravar_alteracao(ctx, c, d.model_dump(), F_CCT, f"Alterou a convenção '{d.sindicato}'")


@router.post("/convencoes/{id_}/inativar")
def inativar_convencao(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, ConvencaoColetiva, id_, "Convenção coletiva")
    return gravar_alteracao(ctx, c, {"ativo": False}, F_CCT, f"Inativou a convenção '{c.sindicato}'")


@router.post("/convencoes/{id_}/ativar")
def ativar_convencao(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, ConvencaoColetiva, id_, "Convenção coletiva")
    _checar_vigencia(ctx, ConvencaoIn(sindicato=c.sindicato, vigencia_inicio=c.vigencia_inicio, vigencia_fim=c.vigencia_fim), ignorar=id_)
    return gravar_alteracao(ctx, c, {"ativo": True}, F_CCT, f"Reativou a convenção '{c.sindicato}'")


# ----------------------------------------------------------------------------------- rubricas
F_RUB = "Manter Rubrica"


@router.get("/rubricas")
def listar_rubricas(id_empresa: int | None = None, busca: str | None = None, ativa: bool | None = None, natureza: str | None = None,
                    pag: Pagina = Depends(), ctx: Contexto = Depends(ANALISTA)):
    q = select(Rubrica, Empresa.nome_empresa).join(Empresa, Empresa.id_empresa == Rubrica.id_empresa).order_by(Empresa.nome_empresa, Rubrica.codigo)
    if id_empresa:
        q = q.where(Rubrica.id_empresa == id_empresa)
    if busca:
        q = q.where(or_(Rubrica.nome_rubrica.like(f"%{busca}%"), Rubrica.codigo.like(f"%{busca}%")))
    if ativa is not None:
        q = q.where(Rubrica.ativa == ativa)
    if natureza:
        q = q.where(Rubrica.natureza == natureza)
    return pag.aplicar(ctx.sessao, q, lambda r, emp: {**_dict(r), "empresa": emp})


@router.get("/rubricas/{id_}")
def obter_rubrica(id_: int, ctx: Contexto = Depends(ANALISTA)):
    return _dict(exigir(ctx, Rubrica, id_, "Rubrica"))


@router.post("/rubricas", status_code=201)
def criar_rubrica(d: RubricaIn, ctx: Contexto = Depends(ANALISTA)):
    exigir(ctx, Empresa, d.id_empresa, "Empresa")
    return gravar_novo(ctx, Rubrica(**d.model_dump()), F_RUB, f"Incluiu a rubrica '{d.codigo} - {d.nome_rubrica}'")


@router.put("/rubricas/{id_}")
def alterar_rubrica(id_: int, d: RubricaIn, ctx: Contexto = Depends(ANALISTA)):
    r = exigir(ctx, Rubrica, id_, "Rubrica")
    if d.id_empresa != r.id_empresa:
        raise ErroNegocio("A empresa de uma rubrica não pode ser alterada.", campos={"id_empresa": "Não pode ser alterada."})
    return gravar_alteracao(ctx, r, d.model_dump(), F_RUB, f"Alterou a rubrica '{d.codigo} - {d.nome_rubrica}'")


@router.post("/rubricas/{id_}/inativar")
def inativar_rubrica(id_: int, ctx: Contexto = Depends(ANALISTA)):
    r = exigir(ctx, Rubrica, id_, "Rubrica")
    return gravar_alteracao(ctx, r, {"ativa": False}, F_RUB, f"Inativou a rubrica '{r.codigo} - {r.nome_rubrica}'")


@router.post("/rubricas/{id_}/ativar")
def ativar_rubrica(id_: int, ctx: Contexto = Depends(ANALISTA)):
    r = exigir(ctx, Rubrica, id_, "Rubrica")
    return gravar_alteracao(ctx, r, {"ativa": True}, F_RUB, f"Reativou a rubrica '{r.codigo} - {r.nome_rubrica}'")


# --------------------------------------------------------------------------------- benefícios
F_BEN = "Manter Benefício"


@router.get("/beneficios")
def listar_beneficios(busca: str | None = None, ativo: bool | None = None, pag: Pagina = Depends(), ctx: Contexto = Depends(ANALISTA)):
    q = select(Beneficio, func.count(ColaboradorBeneficio.id_colaborador_beneficio)) \
        .join(ColaboradorBeneficio, (ColaboradorBeneficio.id_beneficio == Beneficio.id_beneficio)
              & (ColaboradorBeneficio.data_fim.is_(None)), isouter=True).group_by(Beneficio.id_beneficio).order_by(Beneficio.nome)
    if busca:
        q = q.where(or_(Beneficio.nome.like(f"%{busca}%"), Beneficio.tipo.like(f"%{busca}%")))
    if ativo is not None:
        q = q.where(Beneficio.ativo == ativo)
    return pag.aplicar(ctx.sessao, q, lambda b, n: {**_dict(b), "vinculos_abertos": n})


@router.get("/beneficios/{id_}")
def obter_beneficio(id_: int, ctx: Contexto = Depends(ANALISTA)):
    return _dict(exigir(ctx, Beneficio, id_, "Benefício"))


@router.post("/beneficios", status_code=201)
def criar_beneficio(d: BeneficioIn, ctx: Contexto = Depends(ANALISTA)):
    return gravar_novo(ctx, Beneficio(**d.model_dump()), F_BEN, f"Incluiu o benefício '{d.nome}'")


@router.put("/beneficios/{id_}")
def alterar_beneficio(id_: int, d: BeneficioIn, ctx: Contexto = Depends(ANALISTA)):
    b = exigir(ctx, Beneficio, id_, "Benefício")
    return gravar_alteracao(ctx, b, d.model_dump(), F_BEN, f"Alterou o benefício '{d.nome}'")


@router.post("/beneficios/{id_}/inativar")
def inativar_beneficio(id_: int, ctx: Contexto = Depends(ANALISTA)):
    b = exigir(ctx, Beneficio, id_, "Benefício")
    return gravar_alteracao(ctx, b, {"ativo": False}, F_BEN, f"Inativou o benefício '{b.nome}'")


@router.post("/beneficios/{id_}/ativar")
def ativar_beneficio(id_: int, ctx: Contexto = Depends(ANALISTA)):
    b = exigir(ctx, Beneficio, id_, "Benefício")
    return gravar_alteracao(ctx, b, {"ativo": True}, F_BEN, f"Reativou o benefício '{b.nome}'")


# ---------------------------------------------------------------------------- tabelas legais
F_TAB = "Manter Tabelas Legais"


@router.get("/tabelas-legais")
def listar_tabelas(tipo: str | None = None, ctx: Contexto = Depends(ANALISTA)):
    q = select(TabelaLegal).order_by(TabelaLegal.tipo, TabelaLegal.vigencia_inicio.desc(), TabelaLegal.faixa_inicial)
    if tipo:
        q = q.where(TabelaLegal.tipo == tipo)
    return [_dict(t) for t in ctx.sessao.scalars(q)]


@router.post("/tabelas-legais", status_code=201)
def criar_faixa(d: TabelaLegalIn, ctx: Contexto = Depends(ANALISTA)):
    return gravar_novo(ctx, TabelaLegal(**d.model_dump()), F_TAB, f"Incluiu faixa de {d.tipo} (a partir de {d.faixa_inicial})")


@router.put("/tabelas-legais/{id_}")
def alterar_faixa(id_: int, d: TabelaLegalIn, ctx: Contexto = Depends(ANALISTA)):
    t = exigir(ctx, TabelaLegal, id_, "Faixa")
    return gravar_alteracao(ctx, t, d.model_dump(), F_TAB, f"Alterou faixa de {d.tipo} (a partir de {d.faixa_inicial})")


@router.delete("/tabelas-legais/{id_}")
def excluir_faixa(id_: int, ctx: Contexto = Depends(ANALISTA)):
    """Faixa de referência não é dado de folha (os holerites guardam o resultado): pode ser excluída."""
    t = exigir(ctx, TabelaLegal, id_, "Faixa")
    antes = _dict(t)
    ctx.sessao.delete(t)
    ctx.log_e_commit(F_TAB, f"Excluiu faixa de {t.tipo} (a partir de {t.faixa_inicial})", antes, None)
    return {"excluida": True}
