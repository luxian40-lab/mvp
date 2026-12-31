"""Importar prospectos B2B desde Excel."""
import re

import openpyxl
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

@staff_member_required
def importar_prospectos(request):
    """Importar prospectos B2B desde archivo Excel.
    Formato: Teléfono | Nombre Contacto | Email | Empresa
    """
    import re
    context = {}

    if request.method == 'POST':
        archivo = request.FILES.get('archivo_excel')
        if not archivo:
            context['error'] = "Por favor selecciona un archivo Excel"
            return render(request, 'admin/importar_prospectos.html', context)

        try:
            if not archivo.name.endswith(('.xlsx', '.xls')):
                context['error'] = 'El archivo debe ser .xlsx o .xls'
                return render(request, 'admin/importar_prospectos.html', context)

            wb = openpyxl.load_workbook(archivo, data_only=True)
            ws = wb.active

            creados = 0
            actualizados = 0
            errores = []

            def _normalizar_celda(val):
                if val is None:
                    return ''
                if isinstance(val, (int, float)):
                    return str(int(val)) if isinstance(val, float) and val == int(val) else str(val) if isinstance(val, float) else str(val)
                return str(val).strip()

            def _normalizar_telefono(raw):
                tel = re.sub(r'\D', '', raw)
                if tel.startswith('57') and len(tel) == 12:
                    return tel
                if len(tel) == 10 and tel.startswith('3'):
                    return '57' + tel
                if len(tel) == 7 or len(tel) == 10:
                    return '57' + tel
                return tel

            for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                if not row or all(cell is None or str(cell).strip() == '' for cell in row[:2]):
                    continue

                try:
                    telefono_raw = _normalizar_celda(row[0]) if len(row) > 0 else ''
                    nombre = _normalizar_celda(row[1]) if len(row) > 1 else ''
                    email = _normalizar_celda(row[2]) if len(row) > 2 else ''
                    empresa = _normalizar_celda(row[3]) if len(row) > 3 else ''

                    if not telefono_raw:
                        errores.append(f"Fila {row_idx}: Teléfono vacío")
                        continue

                    telefono = _normalizar_telefono(telefono_raw)
                    if not telefono or len(telefono) < 10:
                        errores.append(f"Fila {row_idx}: Teléfono inválido '{telefono_raw}'")
                        continue

                    from ..models import ProspectoB2B
                    prospecto, created = ProspectoB2B.objects.update_or_create(
                        telefono=telefono,
                        defaults={
                            'nombre_contacto': nombre or '',
                            'email': email or '',
                            'empresa': empresa or '',
                            'origen': 'excel',
                        }
                    )
                    if created:
                        creados += 1
                    else:
                        actualizados += 1

                except Exception as e:
                    errores.append(f"Fila {row_idx}: {str(e)}")

            context.update({
                'exito': True,
                'creados': creados,
                'actualizados': actualizados,
                'total': creados + actualizados,
                'advertencias': errores[:20] if errores else [],
            })
        except Exception as e:
            context['error'] = f"Error procesando archivo: {str(e)}"

    return render(request, 'admin/importar_prospectos.html', context)
