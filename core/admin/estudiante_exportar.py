"""Exportaciones Excel y CSV de estudiantes (extracto R6, solo movimiento)."""
from core.admin._common import *  # noqa: F401,F403


class EstudianteExportarMixin:
    @admin.action(description='📊 Exportar estudiantes con cursos a Excel')
    def exportar_estudiantes_por_curso(self, request, queryset):
        """Exporta estudiantes con información detallada de cursos"""
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment

        from core.analitica.export_estudiantes import limpiar_telefono
        
        # Crear workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Estudiantes por Curso"
        
        # Encabezados
        headers = [
            'Nombre', 'Apellido', 'Documento', 'Teléfono', 'Email',
            'Municipio', 'Departamento', 'Ciudad',
            'Organización', 'Grupo', 'Curso', 'Estado', 'Progreso (%)',
            'Fecha registro', 'Activo',
            'Cursos Inscritos', 'Cursos Completados', 'Progreso Promedio',
            'Total Mensajes',
        ]
        ws.append(headers)
        
        # Estilo de encabezados
        header_fill = PatternFill(start_color="4CAF50", end_color="4CAF50", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF", size=12)
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
        
        # Datos
        for estudiante in queryset.select_related('cliente').prefetch_related('grupos'):
            # Calcular estadísticas de cursos
            progresos = ProgresoEstudiante.objects.filter(estudiante=estudiante).select_related('curso')
            total_cursos = progresos.count()
            cursos_completados = progresos.filter(completado=True).count()
            
            # Calcular promedio de progreso
            if total_cursos > 0:
                progreso_promedio = sum([p.porcentaje_avance() for p in progresos]) / total_cursos
            else:
                progreso_promedio = 0

            primer_progreso = progresos.first()
            curso_nombre = primer_progreso.curso.nombre if primer_progreso and primer_progreso.curso_id else ''
            if total_cursos > 1:
                curso_nombre = f"{curso_nombre} (+{total_cursos - 1})" if curso_nombre else f"{total_cursos} cursos"
            estado_prog = 'Sin inscripción'
            pct_prog = 0
            if primer_progreso:
                pct_prog = primer_progreso.porcentaje_avance()
                estado_prog = 'Completado' if primer_progreso.completado else (
                    'En curso' if pct_prog > 0 else 'Sin avance'
                )
            
            # Total mensajes
            total_mensajes = WhatsappLog.objects.filter(telefono=estudiante.telefono).count()
            grupos_txt = ', '.join(g.nombre for g in estudiante.grupos.all()[:5])
            municipio = (estudiante.municipio or '').strip()
            departamento = (getattr(estudiante, 'departamento', '') or '').strip()
            ciudad = municipio
            
            ws.append([
                estudiante.nombre,
                '',
                estudiante.cedula,
                limpiar_telefono(estudiante.telefono),
                '',
                municipio,
                departamento,
                ciudad,
                estudiante.cliente.nombre if estudiante.cliente else 'Sin cliente',
                grupos_txt,
                curso_nombre,
                estado_prog,
                f"{pct_prog:.1f}%",
                estudiante.fecha_registro.strftime('%Y-%m-%d %H:%M'),
                'Sí' if estudiante.activo else 'No',
                total_cursos,
                cursos_completados,
                f"{progreso_promedio:.1f}%",
                total_mensajes,
            ])
        
        # Crear segunda hoja con detalle de cursos
        ws2 = wb.create_sheet("Detalle por Curso")
        headers2 = [
            'Documento', 'Estudiante', 'Teléfono', 'Municipio', 'Departamento',
            'Curso', 'Progreso', 'Estado', 'Fecha Inicio',
        ]
        ws2.append(headers2)
        
        # Estilo
        for cell in ws2[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
        
        # Detalle de cada curso
        for estudiante in queryset:
            progresos = ProgresoEstudiante.objects.filter(estudiante=estudiante).select_related('curso')
            for progreso in progresos:
                ws2.append([
                    estudiante.cedula,
                    estudiante.nombre,
                    limpiar_telefono(estudiante.telefono),
                    estudiante.municipio or '',
                    getattr(estudiante, 'departamento', '') or '',
                    progreso.curso.nombre,
                    f"{progreso.porcentaje_avance()}%",
                    "Completado" if progreso.completado else "En progreso",
                    progreso.fecha_inicio.strftime('%Y-%m-%d'),
                ])
        
        # Ajustar ancho de columnas
        for ws in [wb.active, ws2]:
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(cell.value)
                    except:
                        pass
                ws.column_dimensions[column_letter].width = min(max_length + 2, 50)
        
        # Preparar respuesta HTTP
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = f'attachment; filename=estudiantes_cursos_{datetime.now().strftime("%Y%m%d_%H%M")}.xlsx'
        wb.save(response)
        
        self.message_user(request, f"✅ Exportados {queryset.count()} estudiantes con detalle de cursos", level=messages.SUCCESS)
        return response
    def exportar_plantilla_importacion(self, request):
        """Genera plantilla Excel mejorada con curso y cliente"""
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.comments import Comment
        # from openpyxl.data_validation import DataValidation  # Eliminado, no se usa
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Plantilla Estudiantes"
        
        # Encabezados LatAm: Tipo documento + Documento (+ columnas previas)
        headers = [
            'Tipo documento', 'Documento', 'Nombre Completo', 'Teléfono',
            'Municipio', 'Departamento', 'Género', 'Edad', 'Curso', 'Cliente',
        ]
        ws.append(headers)
        
        # Estilo de encabezados
        header_fill = PatternFill(start_color="2196F3", end_color="2196F3", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF", size=12)
        border = Border(
            left=Side(style='thin', color='FFFFFF'),
            right=Side(style='thin', color='FFFFFF'),
            top=Side(style='thin', color='FFFFFF'),
            bottom=Side(style='thin', color='FFFFFF')
        )
        
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = border
        
        # Comentarios con instrucciones
        ws['A1'].comment = Comment(
            "Tipo: CC, TI, CE, DUI (SV), CURP/INE (MX), DNI, RUT (CL), DPI (GT), CI, PP, OTRO",
            "eki",
        )
        ws['B1'].comment = Comment(
            "Número/ID sin puntos ni espacios. Puede tener letras (CURP, RUT).",
            "eki",
        )
        ws['C1'].comment = Comment("Nombre completo del estudiante", "eki")
        ws['D1'].comment = Comment(
            "WhatsApp CON código de país.\n"
            "IMPORTANTE: formatee la columna como TEXTO (no número).\n"
            "CO: 573001234567 | SV: 50371234567 | MX: 5215512345678",
            "eki",
        )
        ws['E1'].comment = Comment("Municipio / ciudad", "eki")
        ws['F1'].comment = Comment("Departamento / estado / provincia", "eki")
        ws['G1'].comment = Comment("Género: masculino, femenino, otro, no reporta", "eki")
        ws['H1'].comment = Comment("Edad en años", "eki")
        ws['I1'].comment = Comment(
            "Nombre EXACTO del curso (hoja Valores Disponibles).\n"
            "Ej. Cenipalma — Clases Aprende\n"
            "Si es Clases·Aprende, estudia en aula (sin *listo* por WA).",
            "eki",
        )
        ws['J1'].comment = Comment(
            "Nombre EXACTO del Cliente/org (ej. Cenipalma).",
            "eki",
        )
        
        # Obtener cursos y clientes para validación
        cursos = Curso.objects.filter(activo=True).order_by('nombre')
        clientes = Cliente.objects.filter(activo=True).order_by('nombre')
        
        # Agregar ejemplos con datos reales (teléfono como TEXTO para evitar notación científica)
        curso_ejemplo = cursos.first().nombre if cursos.exists() else 'Curso de Café'
        cliente_ejemplo = clientes.first().nombre if clientes.exists() else 'FNC'
        ws.append(['CC', '1234567890', 'Juan Pérez García', '573001234567', 'Manizales', 'Caldas', 'masculino', 35, curso_ejemplo, cliente_ejemplo])
        ws.append(['DUI', '012345678', 'Ana Martínez', '50371234567', 'San Salvador', 'San Salvador', 'femenino', 28, curso_ejemplo, cliente_ejemplo])
        ws.append(['CURP', 'PEGJ850101HDFRRN09', 'José Pérez', '5215512345678', 'CDMX', 'Ciudad de México', 'masculino', 40, '', ''])
        
        # Fila vacía para empezar
        ws.append(['', '', '', '', '', '', '', '', '', ''])

        # Forzar Texto en Documento (B) y Teléfono (D)
        from openpyxl.styles.numbers import FORMAT_TEXT
        for r in range(2, 202):
            ws[f'B{r}'].number_format = FORMAT_TEXT
            ws[f'D{r}'].number_format = FORMAT_TEXT
            for col in ('B', 'D'):
                v = ws[f'{col}{r}'].value
                if v is not None and v != '':
                    ws[f'{col}{r}'].value = str(v)
        
        # Estilo para ejemplos
        example_fill = PatternFill(start_color="FFF9E6", end_color="FFF9E6", fill_type="solid")
        for row in [2, 3, 4]:
            for cell in ws[row]:
                cell.fill = example_fill
                cell.font = Font(italic=True, color="666666", size=10)
        
        # Ajustar anchos
        ws.column_dimensions['A'].width = 14
        ws.column_dimensions['B'].width = 22
        ws.column_dimensions['C'].width = 35
        ws.column_dimensions['D'].width = 18
        ws.column_dimensions['E'].width = 20
        ws.column_dimensions['F'].width = 20
        ws.column_dimensions['G'].width = 16
        ws.column_dimensions['H'].width = 10
        ws.column_dimensions['I'].width = 28
        ws.column_dimensions['J'].width = 22
        
        # Crear hoja con listas de valores disponibles
        ws_ref = wb.create_sheet("Valores Disponibles")
        ws_ref.append(["CURSOS DISPONIBLES", "CLIENTES DISPONIBLES"])
        ws_ref['A1'].font = Font(bold=True, size=12, color="2196F3")
        ws_ref['B1'].font = Font(bold=True, size=12, color="2196F3")
        
        max_rows = max(cursos.count(), clientes.count())
        for i in range(max_rows):
            curso_nombre = cursos[i].nombre if i < cursos.count() else ""
            cliente_nombre = clientes[i].nombre if i < clientes.count() else ""
            ws_ref.append([curso_nombre, cliente_nombre])
        
        ws_ref.column_dimensions['A'].width = 35
        ws_ref.column_dimensions['B'].width = 35
        
        # Agregar hoja de instrucciones
        ws_inst = wb.create_sheet("Instrucciones")
        instrucciones = [
            ["GUÍA RÁPIDA - IMPORTAR ESTUDIANTES A eki (LatAm)"],
            [""],
            ["CAMPOS OBLIGATORIOS:"],
            ["   • Tipo documento: CC, DUI (SV), CURP/INE (MX), DNI, RUT, DPI, CI, PP, OTRO"],
            ["   • Documento: número/ID (puede tener letras, ej. CURP)"],
            ["   • Nombre: Nombre completo del estudiante"],
            ["   • Teléfono: columna D en TEXTO. Ej CO: 573001234567 (no notación científica)"],
            ["   • Municipio / Departamento / Género / Edad"],
            [""],
            ["CAMPOS OPCIONALES:"],
            ["   • Curso / Cliente: ver hoja 'Valores Disponibles'"],
            [""],
            ["COMPATIBILIDAD:"],
            ["   • Plantillas viejas (sin columna Tipo) siguen funcionando → se asume CC"],
            ["   • No uses números de 10 dígitos sin código país fuera de Colombia"],
            [""],
            ["EE.UU.: plantillas Marketing WhatsApp están bloqueadas por Meta (+1)."],
            [""],
            ["PROCESO:"],
            ["   1. Completa 'Plantilla Estudiantes'"],
            ["   2. Admin → Estudiantes → Importar desde Excel"],
            [""],
            ["ERRORES COMUNES: documento o teléfono duplicado; curso/cliente inexistente"],
        ]
        
        for row_data in instrucciones:
            ws_inst.append(row_data)
        
        # Estilo del título
        ws_inst['A1'].font = Font(bold=True, size=16, color="2196F3")
        ws_inst['A1'].alignment = Alignment(horizontal='left', vertical='center')
        
        # Ajustar ancho
        ws_inst.column_dimensions['A'].width = 80
        
        # Preparar respuesta
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = f'attachment; filename=PLANTILLA_IMPORTACION_ESTUDIANTES_eki.xlsx'
        wb.save(response)
        
        # Solo mostrar mensaje si es una acción de admin
        self.message_user(request, "Plantilla de importación descargada. Comparte este archivo con tus clientes.", level=messages.SUCCESS)
        
        return response
    @admin.action(description='📋 Exportar selección (CSV ligero)')
    def exportar_seleccion_ligera(self, request, queryset):
        """Exporta filas visibles/seleccionadas sin hoja de progreso pesada."""
        import csv
        from django.http import HttpResponse
        from datetime import datetime

        resp = HttpResponse(content_type='text/csv; charset=utf-8')
        resp['Content-Disposition'] = (
            f'attachment; filename="estudiantes_{datetime.now():%Y%m%d_%H%M%S}.csv"'
        )
        w = csv.writer(resp)
        w.writerow(['nombre', 'cedula', 'telefono', 'cliente', 'activo'])
        for est in queryset.select_related('cliente'):
            w.writerow([
                est.nombre,
                est.cedula,
                est.telefono,
                est.cliente.nombre if est.cliente_id else '',
                'si' if est.activo else 'no',
            ])
        return resp
