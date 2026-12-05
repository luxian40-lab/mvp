"""Acciones admin WhatsApp masivas (R6 mixin)."""
from core.admin._common import *  # noqa: F401,F403
from core.admin.estudiantes_listado import clasificar_estudiantes_ventana_meta_24h


class EstudianteAccionesWhatsappMixin:
        # ========================================
        # 📢 MEGÁFONO: ENVÍO MASIVO DE MENSAJES
        # ========================================
    
        @admin.action(description='📢 Mensaje libre (ventana 24 h Meta)')
        def enviar_mensaje_masivo(self, request, queryset):
            """
            Permite enviar un mensaje personalizado a múltiples estudiantes seleccionados.
            Útil para avisos de mantenimiento, anuncios importantes, etc.
        
            IMPORTANTE: Valida la ventana de 24 horas de WhatsApp para evitar bloqueos.
            """
            if 'aplicar' in request.POST:
                # El usuario confirmó el envío
                mensaje = request.POST.get('mensaje')
                if not mensaje:
                    self.message_user(request, "⚠️ Debes escribir un mensaje", level=messages.ERROR)
                    return
            
                # Verificar que no esté vacío
                if not mensaje.strip():
                    self.message_user(request, "⚠️ El mensaje no puede estar vacío", level=messages.ERROR)
                    return
            
                enviados = 0
                errores = 0
                errores_detalle = []
            
                for estudiante in queryset:
                    try:
                        # Personalizar mensaje con nombre del estudiante
                        mensaje_personalizado = mensaje.replace('{nombre}', estudiante.nombre)
                        mensaje_personalizado = mensaje_personalizado.replace('{cedula}', estudiante.cedula)
                    
                        # Enviar mensaje
                        resultado = enviar_whatsapp(estudiante.telefono, mensaje_personalizado)
                    
                        if resultado:
                            enviados += 1
                            logger.info(f"📢 Megáfono: Mensaje enviado a {estudiante.nombre}")
                        
                            # Registrar en WhatsappLog
                            WhatsappLog.objects.create(
                                telefono=estudiante.telefono,
                                mensaje=mensaje_personalizado,
                                tipo='SENT',
                                estado='ENVIADO',
                                estudiante=estudiante,
                                mensaje_id=f'megafono_{timezone.now().timestamp()}'
                            )
                        else:
                            errores += 1
                            errores_detalle.append(f"{estudiante.nombre} ({estudiante.telefono})")
                            logger.error(f"❌ Megáfono: Error enviando a {estudiante.nombre}")
                        
                    except Exception as e:
                        errores += 1
                        errores_detalle.append(f"{estudiante.nombre}: {str(e)}")
                        logger.error(f"❌ Megáfono: Error con {estudiante.nombre}: {e}")
            
                # Mostrar resultados
                if enviados > 0:
                    self.message_user(
                        request,
                        f"✅ Mensaje enviado exitosamente a {enviados} estudiante(s)",
                        level=messages.SUCCESS
                    )
            
                if errores > 0:
                    mensaje_error = f"⚠️ Hubo {errores} error(es) al enviar"
                    if errores_detalle:
                        mensaje_error += f": {', '.join(errores_detalle[:5])}"
                        if len(errores_detalle) > 5:
                            mensaje_error += f" y {len(errores_detalle) - 5} más..."
                    self.message_user(request, mensaje_error, level=messages.WARNING)
            
                # Redirigir a la lista de estudiantes
                return redirect('admin:core_estudiante_changelist')
        
            activos, inactivos, sin_interaccion = clasificar_estudiantes_ventana_meta_24h(queryset)

            return render(request, 'admin/enviar_mensaje_masivo.html', {
                'estudiantes': queryset,
                'total_estudiantes': queryset.count(),
                'activos': activos,
                'inactivos': inactivos,
                'sin_interaccion': sin_interaccion,
                'total_activos': len(activos),
                'total_inactivos': len(inactivos),
                'total_sin_interaccion': len(sin_interaccion),
                'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
                'title': 'Mensaje libre (ventana 24 h Meta)',
            })
    
        # ========================================
        # 📢 ANUNCIO GRUPAL (Difusión Simulada)
        # ========================================
    
        @admin.action(description='📣 Plantilla Twilio (legado)')
        def enviar_anuncio_grupal(self, request, queryset):
            """
            Envía el mismo mensaje a múltiples estudiantes usando template aprobado de Twilio.
            Ideal para: PQRS, anuncios de clases, notificaciones importantes.
            """
            from core.canal.envios import enviar_whatsapp_twilio_content_template
        
            if 'aplicar' in request.POST:
                mensaje = request.POST.get('mensaje', '').strip()
            
                # Debug: Ver qué datos llegan
                logger.info(f"📋 POST data: {dict(request.POST)}")
            
                if not mensaje:
                    self.message_user(request, "⚠️ Debes escribir un mensaje", level=messages.ERROR)
                    # Regresar al formulario con los estudiantes seleccionados
                    return render(request, 'admin/enviar_anuncio_grupal.html', {
                        'estudiantes': queryset,
                        'total_estudiantes': queryset.count(),
                        'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
                        'title': 'Plantilla Twilio (legado)',
                        'mensaje': mensaje,  # Preservar mensaje ingresado
                    })
            
                # Reconstruir queryset desde los IDs en POST
                estudiante_ids = request.POST.getlist(helpers.ACTION_CHECKBOX_NAME)
                if estudiante_ids:
                    queryset = Estudiante.objects.filter(id__in=estudiante_ids)
            
                if not queryset.exists():
                    self.message_user(request, "⚠️ No se encontraron estudiantes seleccionados", level=messages.ERROR)
                    return redirect('admin:core_estudiante_changelist')
            
                # Verificar que el template esté configurado
                content_sid = getattr(settings, 'TWILIO_TEMPLATE_ANUNCIO_GRUPAL', None)
                logger.info(f"🔧 Content SID: {content_sid}")
            
                if not content_sid:
                    self.message_user(
                        request, 
                        "⚠️ Template de Twilio no configurado. Configura TWILIO_TEMPLATE_ANUNCIO_GRUPAL en .env",
                        level=messages.ERROR
                    )
                    # Regresar al formulario con el mensaje preservado
                    return render(request, 'admin/enviar_anuncio_grupal.html', {
                        'estudiantes': queryset,
                        'total_estudiantes': queryset.count(),
                        'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
                        'title': 'Plantilla Twilio (legado)',
                        'mensaje': mensaje,
                    })
            
                enviados = 0
                errores = 0
                errores_detalle = []
            
                for estudiante in queryset:
                    try:
                        # Variables del template:
                        # {{1}} = Nombre del estudiante
                        # {{2}} = Contenido del mensaje
                        # {{3}} = Enlace del grupo
                        variables = {
                            '1': estudiante.nombre,
                            '2': mensaje
                        }
                    
                        # Enviar con template de Twilio
                        resultado = enviar_whatsapp_twilio_content_template(
                            telefono=estudiante.telefono,
                            content_sid=content_sid,
                            variables=variables
                        )
                    
                        if resultado.get('success'):
                            enviados += 1
                            logger.info(f"📣 Anuncio grupal enviado a {estudiante.nombre}")
                        else:
                            errores += 1
                            errores_detalle.append(estudiante.nombre)
                            logger.error(f"❌ Error enviando anuncio a {estudiante.nombre}: {resultado.get('response')}")
                        
                    except Exception as e:
                        errores += 1
                        errores_detalle.append(f"{estudiante.nombre}: {str(e)}")
                        logger.error(f"❌ Error con {estudiante.nombre}: {e}")
            
                # Mostrar resultados
                if enviados > 0:
                    self.message_user(
                        request,
                        f"✅ Anuncio enviado exitosamente a {enviados} estudiante(s)",
                        level=messages.SUCCESS
                    )
            
                if errores > 0:
                    mensaje_error = f"⚠️ Hubo {errores} error(es)"
                    if errores_detalle:
                        mensaje_error += f": {', '.join(errores_detalle[:3])}"
                        if len(errores_detalle) > 3:
                            mensaje_error += f" y {len(errores_detalle) - 3} más"
                    self.message_user(request, mensaje_error, level=messages.WARNING)
            
                # Redirigir a la lista de estudiantes
                return redirect('admin:core_estudiante_changelist')
        
            # Mostrar formulario
            return render(request, 'admin/enviar_anuncio_grupal.html', {
                'estudiantes': queryset,
                'total_estudiantes': queryset.count(),
                'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
                'title': 'Plantilla Twilio (legado)',
            })
    
        # ========================================
        # 👥 INVITACIÓN A GRUPO DE WHATSAPP
        # ========================================
    
        @admin.action(description='🔗 Invitar a grupo de WhatsApp')
        def invitar_a_grupo_whatsapp(self, request, queryset):
            """
            Envía invitación con enlace al grupo de WhatsApp.
            Puede usar el enlace del curso o del cliente, o uno personalizado.
            """
            if 'aplicar' in request.POST:
                enlace_tipo = request.POST.get('enlace_tipo')  # 'curso', 'cliente', 'personalizado'
                curso_id = request.POST.get('curso_id')
                enlace_personalizado = request.POST.get('enlace_personalizado')
                mensaje_intro = request.POST.get('mensaje_intro', '')
            
                # Determinar el enlace a usar
                enlace_grupo = None
            
                if enlace_tipo == 'curso' and curso_id:
                    try:
                        curso = Curso.objects.get(id=curso_id)
                        enlace_grupo = curso.enlace_grupo_whatsapp
                        if not enlace_grupo:
                            self.message_user(
                                request,
                                f"⚠️ El curso '{curso.nombre}' no tiene un enlace de grupo configurado",
                                level=messages.ERROR
                            )
                            return
                    except Curso.DoesNotExist:
                        self.message_user(request, "⚠️ Curso no encontrado", level=messages.ERROR)
                        return
            
                elif enlace_tipo == 'cliente':
                    # Usar el enlace del cliente del primer estudiante
                    primer_estudiante = queryset.first()
                    if primer_estudiante and primer_estudiante.cliente:
                        enlace_grupo = primer_estudiante.cliente.enlace_grupo_whatsapp
                        if not enlace_grupo:
                            self.message_user(
                                request,
                                f"⚠️ El cliente '{primer_estudiante.cliente.nombre}' no tiene un enlace de grupo configurado",
                                level=messages.ERROR
                            )
                            return
                    else:
                        self.message_user(
                            request,
                            "⚠️ Los estudiantes no tienen cliente asignado o el cliente no tiene enlace de grupo",
                            level=messages.ERROR
                        )
                        return
            
                elif enlace_tipo == 'personalizado':
                    enlace_grupo = enlace_personalizado
                    if not enlace_grupo or not enlace_grupo.startswith('https://chat.whatsapp.com/'):
                        self.message_user(
                            request,
                            "⚠️ Enlace personalizado inválido. Debe ser: https://chat.whatsapp.com/xxxxx",
                            level=messages.ERROR
                        )
                        return
            
                if not enlace_grupo:
                    self.message_user(request, "⚠️ No se pudo determinar el enlace del grupo", level=messages.ERROR)
                    return
            
                # Construir mensaje
                mensaje_base = mensaje_intro if mensaje_intro else "¡Hola! Te invitamos a unirte a nuestro grupo de WhatsApp:"
            
                enviados = 0
                errores = 0
                errores_detalle = []
            
                for estudiante in queryset:
                    try:
                        from core.canal.envios import enviar_whatsapp_twilio_content_template
                    
                        # Verificar que el template esté configurado
                        content_sid = settings.TWILIO_TEMPLATE_INVITACION_GRUPO
                        if not content_sid:
                            self.message_user(
                                request,
                                "⚠️ Template de invitación no configurado. Configura TWILIO_TEMPLATE_INVITACION_GRUPO en .env",
                                level=messages.ERROR
                            )
                            return
                    
                        # Variables del template:
                        # {{1}} = Nombre del estudiante
                        # {{2}} = Mensaje de introducción (opcional)
                        # {{3}} = Enlace del grupo
                        mensaje_intro_final = mensaje_intro if mensaje_intro else "¡Hola! Te invitamos a unirte a nuestro grupo de WhatsApp."
                    
                        variables = {
                            '1': estudiante.nombre,
                            '2': mensaje_intro_final,
                            '3': enlace_grupo
                        }
                    
                        # Enviar con template de Twilio
                        resultado = enviar_whatsapp_twilio_content_template(
                            telefono=estudiante.telefono,
                            content_sid=content_sid,
                            variables=variables
                        )
                    
                        if resultado.get('success'):
                            enviados += 1
                            logger.info(f"🔗 Invitación a grupo enviada a {estudiante.nombre}")
                        else:
                            errores += 1
                            errores_detalle.append(estudiante.nombre)
                            logger.error(f"❌ Error enviando invitación a {estudiante.nombre}: {resultado.get('response')}")
                        
                    except Exception as e:
                        errores += 1
                        errores_detalle.append(f"{estudiante.nombre}: {str(e)}")
                        logger.error(f"❌ Error con {estudiante.nombre}: {e}")
            
                # Mostrar resultados
                if enviados > 0:
                    self.message_user(
                        request,
                        f"✅ Invitación enviada exitosamente a {enviados} estudiante(s)",
                        level=messages.SUCCESS
                    )
            
                if errores > 0:
                    mensaje_error = f"⚠️ {errores} error(es)"
                    if errores_detalle:
                        mensaje_error += f": {', '.join(errores_detalle[:3])}"
                    self.message_user(request, mensaje_error, level=messages.WARNING)
            
                # Redirigir a la lista de estudiantes
                return redirect('admin:core_estudiante_changelist')
        
            # GET - Mostrar formulario
            # Obtener cursos y clientes con enlaces configurados
            cursos_con_enlace = Curso.objects.exclude(enlace_grupo_whatsapp='').values('id', 'nombre', 'emoji')
        
            # Verificar si los estudiantes tienen cliente
            clientes_ids = queryset.values_list('cliente_id', flat=True).distinct()
            clientes_con_enlace = Cliente.objects.filter(
                id__in=clientes_ids
            ).exclude(enlace_grupo_whatsapp='').values('id', 'nombre')
        
            return render(request, 'admin/invitar_grupo_whatsapp.html', {
                'estudiantes': queryset,
                'total_estudiantes': queryset.count(),
                'cursos_con_enlace': cursos_con_enlace,
                'clientes_con_enlace': clientes_con_enlace,
                'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
                'title': 'Invitar a Grupo de WhatsApp',
            })
    
        # ✅ Acción para enviar mensaje manual de prueba
        def enviar_mensaje_manual(self, request, queryset):
            """Permite enviar un mensaje de prueba a los estudiantes seleccionados"""
            if 'aplicar' in request.POST:
                # El usuario confirmó el envío
                mensaje = request.POST.get('mensaje')
                if not mensaje:
                    self.message_user(request, "⚠️ Debes escribir un mensaje", level=messages.ERROR)
                    return
            
                enviados = 0
                errores = 0
                for estudiante in queryset:
                    try:
                        telefono = estudiante.telefono
                        if not telefono.startswith('whatsapp:'):
                            telefono = f'whatsapp:{telefono}'
                    
                        # Enviar con Twilio
                        resultado = enviar_whatsapp_twilio(
                            telefono=telefono,
                            texto=mensaje,
                            mensaje_id_referencia=None
                        )
                    
                        if resultado.get('success'):
                            # Registrar en log
                            WhatsappLog.objects.create(
                                telefono=estudiante.telefono,
                                mensaje=mensaje,
                                mensaje_id=resultado.get('mensaje_id'),
                                tipo='SENT',
                                estado='sent'
                            )
                            enviados += 1
                            logger.info(f"✅ Mensaje manual enviado a {estudiante.nombre} ({estudiante.telefono})")
                        else:
                            errores += 1
                            logger.error(f"❌ Error al enviar a {estudiante.telefono}: {resultado.get('error')}")
                
                    except Exception as e:
                        errores += 1
                        logger.error(f"❌ Excepción al enviar a {estudiante.telefono}: {str(e)}")
            
                if enviados > 0:
                    self.message_user(request, f"✅ Mensaje enviado exitosamente a {enviados} estudiante(s)", level=messages.SUCCESS)
                if errores > 0:
                    self.message_user(request, f"⚠️ Hubo {errores} error(es) al enviar", level=messages.WARNING)
            
                # Redirigir a la lista de estudiantes
                return redirect('admin:core_estudiante_changelist')
        
            # Mostrar formulario de confirmación
            return render(request, 'admin/enviar_mensaje_manual.html', {
                'estudiantes': queryset,
                'action_checkbox_name': admin.helpers.ACTION_CHECKBOX_NAME,
            })
    
        enviar_mensaje_manual.short_description = "📤 Enviar mensaje de prueba"
    
