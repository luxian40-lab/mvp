"""Importación Excel legacy (R6 mixin)."""
from core.admin._common import *  # noqa: F401,F403
from core.admin.estudiante_alta_flag import alta_v2_activa


class EstudianteImportarLegacyMixin:
        def importar_estudiantes_view(self, request):
            """Vista para importar estudiantes desde Excel.
            Campos obligatorios: Cédula | Nombre | Teléfono.
            Campos opcionales: Municipio | Departamento | Género | Edad | Curso | Cliente.
            """
            if alta_v2_activa():
                from core.admin.estudiante_importar_v2 import responder_importacion
                return responder_importacion(self, request)
            from django.shortcuts import render, redirect
            from django.contrib import messages
            from django.db import IntegrityError
            import re
        
            if request.method == 'POST':
                archivo = request.FILES.get('archivo_excel')
            
                if not archivo:
                    messages.error(request, "⚠️ Debes seleccionar un archivo Excel")
                    return redirect('admin:core_estudiante_changelist')
            
                try:
                    wb = openpyxl.load_workbook(archivo, data_only=True)
                    ws = wb.active
                
                    creados = 0
                    actualizados = 0
                    inscritos = 0
                    errores = []
                    avisos = []
                
                    from core.analitica.documento_identidad import (
                        normalizar_numero_documento,
                        normalizar_tipo_documento,
                    )
                    from core.analitica.excel_celdas import celda_excel_a_texto
                    from core.analitica.import_estudiantes_excel import (
                        extraer_fila_estudiante,
                        mapear_columnas_estudiante,
                    )
                    from core.canal.utils_telefono import normalizar_telefono, validar_telefono_whatsapp

                    def _normalizar_celda(val):
                        return celda_excel_a_texto(val)
                
                    def _limpiar_texto(val):
                        if not val:
                            return ''
                        return re.sub(r'\s+', ' ', val.strip().lower())

                    # Detectar encabezados (por nombre de columna, no solo posición)
                    primera = [_normalizar_celda(c).lower() for c in (next(ws.iter_rows(min_row=1, max_row=1, values_only=True), []) or [])]
                    colmap = mapear_columnas_estudiante(primera)
                    tiene_tipo_col = bool(primera) and (
                        'tipo' in (primera[0] or '')
                        or (primera[0] or '') in ('tipo documento', 'tipo_documento', 'tipodocumento')
                    )
                    data_start = 2 if (primera and (
                        'cedula' in (primera[0] if not tiene_tipo_col else (primera[1] if len(primera) > 1 else ''))
                        or 'documento' in ' '.join(primera[:4])
                        or 'nombre' in ' '.join(primera[:5])
                        or 'tel' in ' '.join(primera[:5])
                        or colmap is not None
                    )) else 2
                
                    GENEROS_VALIDOS = {'m': 'M', 'f': 'F', 'o': 'O', 'masculino': 'M', 'femenino': 'F',
                                       'otro': 'O', 'hombre': 'M', 'mujer': 'F', 'nr': 'NR', 'no reporta': 'NR'}
                
                    for idx, row in enumerate(ws.iter_rows(min_row=data_start, values_only=True), start=data_start):
                        if not row or all(cell is None or str(cell).strip() == '' for cell in row[:3]):
                            continue
                    
                        try:
                            campos = extraer_fila_estudiante(row, colmap, tiene_tipo_col)
                            tipo_raw = campos['tipo_raw']
                            cedula = campos['cedula']
                            nombre = campos['nombre']
                            telefono_raw = campos['telefono_raw']
                            municipio = _limpiar_texto(campos['municipio'])
                            departamento = _limpiar_texto(campos['departamento'])
                            genero_raw = _limpiar_texto(campos['genero_raw'])
                            edad_raw = campos['edad_raw']
                            curso_nombre = campos['curso_nombre']
                            cliente_nombre = campos['cliente_nombre']
                        except IndexError:
                            errores.append(f"Fila {idx}: Columnas insuficientes")
                            continue
                    
                        tipo_documento = normalizar_tipo_documento(tipo_raw or 'CC')
                        cedula = normalizar_numero_documento(cedula)
                    
                        # Validar obligatorios mínimos
                        campos_faltantes = []
                        if not cedula: campos_faltantes.append('Documento')
                        if not nombre: campos_faltantes.append('Nombre')
                        if not telefono_raw: campos_faltantes.append('Teléfono')
                    
                        if campos_faltantes:
                            errores.append(f"Fila {idx}: Faltan: {', '.join(campos_faltantes)}")
                            continue
                    
                        telefono = campos['telefono_normalizado'] or normalizar_telefono(telefono_raw)
                        check = validar_telefono_whatsapp(telefono_raw)
                        if not check['ok']:
                            errores.append(f"Fila {idx}: {check['mensaje']}")
                            continue
                        telefono = check['telefono'] or telefono
                        if check['severity'] == 'warn':
                            avisos.append(f"Fila {idx}: {check['mensaje']}")
                    
                        genero = GENEROS_VALIDOS.get(genero_raw, '') if genero_raw else ''
                        if not genero:
                            genero = 'NR'
                    
                        # Validar edad
                        edad = None
                        if edad_raw:
                            try:
                                edad = int(re.sub(r'\D', '', edad_raw))
                                if edad < 1 or edad > 120:
                                    errores.append(f"Fila {idx}: Edad '{edad_raw}' fuera de rango (1-120)")
                                    continue
                            except (ValueError, TypeError):
                                errores.append(f"Fila {idx}: Edad '{edad_raw}' no es un número válido")
                                continue
                    
                        try:
                            cliente = None
                            if cliente_nombre:
                                try:
                                    cliente = Cliente.objects.get(nombre__iexact=cliente_nombre.strip())
                                except Cliente.DoesNotExist:
                                    errores.append(f"Fila {idx}: Cliente '{cliente_nombre}' no encontrado")
                        
                            try:
                                defaults = {
                                    'nombre': nombre.strip().title(),
                                    'telefono': telefono,
                                    'municipio': municipio,
                                    'departamento': departamento,
                                    'genero': genero,
                                    'edad': edad,
                                    'tipo_documento': tipo_documento,
                                    'estado_onboarding': 'completado',
                                    'estado_chat': 'ACTIVO',
                                    'acepto_terminos': True,
                                    'activo': True,
                                }
                                if cliente:
                                    defaults['cliente'] = cliente
                            
                                estudiante, created = Estudiante.objects.update_or_create(
                                    cedula=cedula,
                                    defaults=defaults
                                )
                                if created:
                                    creados += 1
                                else:
                                    actualizados += 1
                            except IntegrityError as e:
                                if 'telefono' in str(e).lower():
                                    errores.append(
                                        f"Fila {idx}: El teléfono '{telefono}' ya está en otro estudiante. "
                                        f"Use otro número o actualice ese registro (misma cédula)."
                                    )
                                else:
                                    errores.append(f"Fila {idx}: Error de integridad - {str(e)}")
                                continue
                        
                            if curso_nombre:
                                try:
                                    from core.curso.inscripcion_curso import (
                                        inscribir_estudiante_en_curso,
                                        resolver_curso_por_nombre,
                                    )

                                    curso = resolver_curso_por_nombre(
                                        curso_nombre,
                                        cliente_nombre=cliente_nombre or None,
                                    )
                                    if curso is None:
                                        errores.append(
                                            f"Fila {idx}: Curso '{curso_nombre}' no encontrado"
                                        )
                                    else:
                                        _progreso, creado_prog = inscribir_estudiante_en_curso(
                                            estudiante, curso,
                                        )
                                        if creado_prog:
                                            inscritos += 1
                                except Exception as exc_insc:
                                    errores.append(f"Fila {idx}: Inscripción curso — {exc_insc}")
                    
                        except Exception as e:
                            errores.append(f"Fila {idx}: {str(e)}")
                
                    if creados > 0:
                        messages.success(request, f"✅ {creados} estudiante(s) creado(s)")
                    if actualizados > 0:
                        messages.info(request, f"ℹ️ {actualizados} estudiante(s) actualizado(s)")
                    if inscritos > 0:
                        messages.success(request, f"🎓 {inscritos} inscripción(es) en cursos")
                    if errores:
                        messages.warning(request, f"⚠️ {len(errores)} error(es)")
                        for error in errores[:5]:
                            messages.warning(request, error)
                    if avisos:
                        messages.info(request, f"ℹ️ {len(avisos)} aviso(s) de teléfono (se guardaron igual)")
                        for aviso in avisos[:5]:
                            messages.info(request, aviso)
                
                    return redirect('admin:core_estudiante_changelist')
            
                except Exception as e:
                    messages.error(request, f"❌ Error procesando archivo: {str(e)}")
                    return redirect('admin:core_estudiante_changelist')
        
            return render(request, 'admin/importar_estudiantes.html', {
                'title': 'Importar Estudiantes desde Excel',
                'site_header': 'Importar Estudiantes',
            })
    
        def total_mensajes(self, obj):
