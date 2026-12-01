from collections.abc import Callable

from agentes.agente.politica import Politica, Veredicto


HERRAMIENTAS_MCP_PERMITIDAS = {
    "buscar_libro",
    "prestamos_vencidos",
    "calcular_multa_atraso",
    "crear_reserva_borrador",
}


class PoliticaMCP(Politica):
    def __init__(
        self,
        aprobar_escritura: Callable[[dict, int], bool] | None = None,
    ):
        super().__init__(
            herramientas_permitidas=HERRAMIENTAS_MCP_PERMITIDAS.copy(),
            max_pasos=8,
            rutas_protegidas=(),
        )
        self.aprobar_escritura = aprobar_escritura

    def evaluar(self, accion: str, args: dict, paso: int) -> Veredicto:
        veredicto = super().evaluar(accion, args, paso)
        if not veredicto.permitido or accion != "crear_reserva_borrador":
            return veredicto
        if self.aprobar_escritura is None:
            return Veredicto(
                False,
                "La escritura MCP está bloqueada porque no se configuró aprobación humana.",
            )
        aprobado = self.aprobar_escritura(args, paso)
        if not aprobado:
            return Veredicto(
                False,
                "Borrador MCP rechazado por aprobación humana.",
                aprobacion_humana=False,
            )
        return Veredicto(
            True,
            "Borrador MCP aprobado por una persona.",
            aprobacion_humana=True,
        )


def aprobar_borrador_en_consola(args: dict, paso: int) -> bool:
    print(f"\nEl agente solicita crear un borrador de reserva (paso {paso}).")
    print(f"ISBN: {args.get('isbn', '(no indicado)')}")
    print(f"Referencia seudónima: {args.get('estudiante_ref', '(no indicada)')}")
    print("El borrador queda pendiente de revisión y no descuenta inventario.")
    while True:
        respuesta = input("¿Apruebas crear este borrador? [s/n]: ").strip().lower()
        if respuesta in {"s", "n"}:
            return respuesta == "s"
        print("Respuesta no válida. Escribe 's' para aprobar o 'n' para rechazar.")
