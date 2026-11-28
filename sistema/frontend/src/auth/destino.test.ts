import { describe, expect, it } from "vitest";
import { destinoAposLogin } from "./AuthContext";

describe("destinoAposLogin", () => {
  it("sem página anterior vai para a página inicial do perfil", () => {
    expect(destinoAposLogin("ADMINISTRADOR")).toBe("/admin/usuarios");
    expect(destinoAposLogin("ANALISTA", "/login")).toBe("/");
    expect(destinoAposLogin("COLABORADOR")).toBe("/portal");
  });

  it("volta para a página anterior quando ela é da área do perfil", () => {
    expect(destinoAposLogin("ADMINISTRADOR", "/admin/auditoria")).toBe("/admin/auditoria");
    expect(destinoAposLogin("ANALISTA", "/folha/calculo")).toBe("/folha/calculo");
    expect(destinoAposLogin("COLABORADOR", "/portal/ferias")).toBe("/portal/ferias");
  });

  it("ignora a página anterior de outra área (regressão: admin caía em Meus dados)", () => {
    expect(destinoAposLogin("ADMINISTRADOR", "/portal/meus-dados")).toBe("/admin/usuarios");
    expect(destinoAposLogin("COLABORADOR", "/folha/calculo")).toBe("/portal");
    expect(destinoAposLogin("ANALISTA", "/admin/usuarios")).toBe("/");
  });
});
