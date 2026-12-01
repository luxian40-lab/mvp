import pytest

from core.conversacion.correccion_datos import (
    es_comando_correccion,
    es_keyword_correccion,
    iniciar_flujo_correccion,
    normalizar_texto,
    procesar_flujo_correccion,
)
from core.conversacion.contexto import CORTAR, Contexto
from core.models import Cliente, Estudiante, SolicitudSoporte


@pytest.mark.django_db
def test_normalizar_texto_menu_con_tilde():
    assert normalizar_texto("Menú") == "menu"


@pytest.mark.django_db
def test_flujo_correccion_nombre_actualiza_y_audita():
    cliente = Cliente.objects.create(
        nombre="Cliente Test",
        nit="900123123-1",
        contacto_principal="Admin Test",
        email="admin@test.com",
        telefono="573001112233",
        activo=True,
    )
    est = Estudiante.objects.create(
        cedula="123456789",
        nombre="Nombre Viejo",
        telefono="573001110000",
        cliente=cliente,
        estado_chat="ACTIVO",
        estado_onboarding="completado",
        acepto_terminos=True,
        activo=True,
    )

    msg_inicio = iniciar_flujo_correccion(est)
    assert "Correccion de datos" in msg_inicio

    msg_opcion = procesar_flujo_correccion(est, "1")
    assert "nombre completo" in msg_opcion.lower()

    msg_final = procesar_flujo_correccion(est, "Pedro Perez")
    est.refresh_from_db()
    assert est.nombre == "Pedro Perez"
    assert "[SEND_BUTTON:continuemos]" in msg_final
    assert est.contexto_temporal is None
    assert SolicitudSoporte.objects.filter(estudiante=est, keyword_usada="autocorreccion").exists()


@pytest.mark.django_db
def test_flujo_correccion_valida_opcion():
    cliente = Cliente.objects.create(
        nombre="Cliente Test 2",
        nit="900123123-2",
        contacto_principal="Admin Test",
        email="admin2@test.com",
        telefono="573001112234",
        activo=True,
    )
    est = Estudiante.objects.create(
        cedula="123456788",
        nombre="Nombre Test",
        telefono="573001110001",
        cliente=cliente,
        estado_chat="ACTIVO",
        estado_onboarding="completado",
        acepto_terminos=True,
        activo=True,
    )
    iniciar_flujo_correccion(est)
    msg = procesar_flujo_correccion(est, "9")
    assert "1, 2 o 3" in msg
def _estudiante_para_prioridad(sufijo, estado_onboarding, contexto):
    cliente = Cliente.objects.create(
        nombre=f"Cliente Prioridad {sufijo}",
        nit=f"900777{sufijo}-1",
        contacto_principal="Admin Test",
        email=f"prio{sufijo}@test.com",
        telefono=f"5730077{sufijo}00",
        activo=True,
    )
    return Estudiante.objects.create(
        cedula=f"77{sufijo}0001",
        nombre="Estudiante Reto",
        telefono=f"5730099{sufijo}11",
        cliente=cliente,
        estado_chat="ACTIVO",
        estado_onboarding=estado_onboarding,
        acepto_terminos=True,
        activo=True,
        contexto_temporal=contexto,
    )


def _contexto_prioridad(est, texto):
    return Contexto(
        estudiante=est,
        msg_body=texto,
        msg_from=f"whatsapp:+{est.telefono}",
        telefono_limpio=est.telefono,
        estado_chat="ACTIVO",
    )


@pytest.mark.parametrize(
    "texto",
    ["corregir datos", "Corregir mis datos", "modificar datos", "cambiar datos", "editar datos", "actualizar datos"],
)
def test_es_comando_correccion_acepta_frases_exactas(texto):
    assert es_comando_correccion(normalizar_texto(texto))


@pytest.mark.parametrize(
    "texto",
    [
        "No necesito corregir nada",
        "Yo no he pedido correcciones",
        "Mi reto personal será modificar mis hábitos y corregir errores",
        "no salen mis datos",
    ],
)
def test_es_comando_correccion_no_se_dispara_con_texto_libre(texto):
    assert not es_comando_correccion(normalizar_texto(texto))


@pytest.mark.django_db
def test_respuesta_de_reto_con_corregir_no_abre_flujo_ni_cambia_estado():
    from core.conversacion.estados import prioridad_global

    ctx = {"tipo": "reto_facilitador", "reto_texto": "Reto", "progreso_id": 1, "es_final": True}
    est = _estudiante_para_prioridad("11", "esperando_respuesta_reto", dict(ctx))
    respuesta = prioridad_global.manejar(
        _contexto_prioridad(est, "Mi reto personal será corregir mis hábitos de trabajo")
    )
    est.refresh_from_db()
    assert respuesta is None
    assert est.contexto_temporal.get("tipo") == "reto_facilitador"
    assert est.contexto_temporal.get("reto_texto") == "Reto"


@pytest.mark.django_db
def test_comando_exacto_en_reto_abre_correccion(monkeypatch):
    from core.conversacion.estados import prioridad_global
    from core.lineas import salida_turno

    enviados = []
    monkeypatch.setattr(salida_turno, "enviar_respuesta_turno", lambda tel, txt, **kw: enviados.append(txt))
    est = _estudiante_para_prioridad("12", "esperando_respuesta_reto", {"tipo": "reto_facilitador", "reto_texto": "R"})
    respuesta = prioridad_global.manejar(_contexto_prioridad(est, "corregir datos"))
    est.refresh_from_db()
    assert respuesta == CORTAR
    assert est.contexto_temporal.get("tipo") == "correccion_datos"
    assert enviados and "Correccion de datos" in enviados[0]


@pytest.mark.django_db
def test_fuera_de_reto_corregir_sigue_abriendo_flujo(monkeypatch):
    from core.conversacion.estados import prioridad_global
    from core.lineas import salida_turno

    monkeypatch.setattr(salida_turno, "enviar_respuesta_turno", lambda tel, txt, **kw: None)
    est = _estudiante_para_prioridad("13", "completado", {})
    respuesta = prioridad_global.manejar(_contexto_prioridad(est, "quiero corregir mi nombre"))
    est.refresh_from_db()
    assert respuesta == CORTAR
    assert est.contexto_temporal.get("tipo") == "correccion_datos"