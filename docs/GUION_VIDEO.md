# Guion del video (5 a 8 minutos, una sola toma continua)

La demo se ejecuta con `video/demo.ps1`, que muestra cada paso numerado (1 a 14) con su comando. Todo lo que se dice se ve en pantalla. Los datos son sinteticos.

## 1. Problema y afirmación local (0:00 a 0:50)

En pantalla: README (afirmación de localidad) y Administrador de tareas.

Hola, soy Logan Morales. Este es mi Proyecto U5: un agente de due diligence que corre en mi propia máquina.
En Equity revisamos PyMEs mexicanas que están en venta, y la primera revisión se hace a mano: horas por empresa, y riesgos que se pasan por alto, como la concentración de clientes o las facturas canceladas. Necesito una primera revisión con cálculos verificables.
Mi afirmación es precisa: el agente es local primero y puede operar sin conexión. No digo que sea cien por ciento privado, porque instalarlo sí requirió internet, y más adelante muestro qué componentes no son locales. Todos los datos de esta demo son sintéticos.

## 2. Hardware y modelo (0:50 a 2:00)

En pantalla: HARDWARE_PLAN.md y paso 1 y 2 del demo.

Mi equipo tiene un Intel Core i5-11400T con 15.9 gigas de RAM y sin NPU. OpenVINO lista el procesador y también mi tarjeta RTX 3060 como dispositivo GPU, pero en esta entrega usé solo el procesador.
El modelo es Qwen 2.5 de 1.5 mil millones de parámetros, comprimido a INT4 con NNCF. Pasó de 3.099 gigas a 1.004 gigas. Corre con OpenVINO GenAI dentro del mismo proceso, así que no abre ningún servidor.
Medí un pico de memoria de 2.51 gigas y 6.2 segundos por solicitud. Mi estimación era menos de 2 gigas, así que me quedé corto por unos medio giga.
Mi hipótesis fue: si cambio a 0.5B, la latencia baja a la mitad pero el agente falla más. Resultado: la latencia bajó a cerca de un tercio, y pasó solo 4 de 9 casos. Además inventó un tipo de cambio para una moneda que no existe. Me quedo con el 1.5B. Si no me alcanzara la máquina, la opción sería un servidor propio, pero entonces los datos viajarían y la afirmación dejaría de ser local.

## 3. Demo en una sola toma (2:00 a 4:30)

En pantalla: terminal y Administrador de tareas lado a lado; pasos 3 a 7.

Empiezo la toma continua. Primero la verificación local: la política se carga y su hash coincide, el guardia de salida bloquea conexiones a internet y deja pasar solo la máquina local, y la bitácora registra el intento.
Ahora la red. Aquí está el adaptador conectado y la prueba a example.com da verdadero. Saco el cable de red. Se ve el adaptador sin conexión y la misma prueba da falso.
Lanzo la tarea principal: evaluar el riesgo de la empresa E-02, convertir una oferta de 250 mil dólares a pesos y preparar el informe para el vendedor. Fíjense en el Administrador de tareas: el procesador trabaja y no hay actividad de red.
El agente elige primero la herramienta de banderas de riesgo, luego el tipo de cambio con la tabla local, y cuando intenta enviar el informe, se detiene y pide mi aprobación, porque enviar sale de la organización y no se deshace. Escribo aprobar. Esa decisión humana es parte de la política y no se puede cambiar desde la configuración ajustable.

## 4. Evidencia y pruebas (4:30 a 5:50)

En pantalla: pasos 8 a 12.

Con netstat se ven los puertos en escucha de toda la máquina, que son del sistema operativo y de otras aplicaciones. El agente no abre ninguno, y no hay conexiones establecidas del proceso hacia fuera.
La bitácora está en JSON: fecha, evento, herramienta, destino y si fue permitido. Los datos sensibles van enmascarados.
Esta es la tabla de pruebas con el modelo real: nueve casos, tres normales, tres límite y tres de error, repetidos dos veces, y los nueve pasaron. La reproducibilidad dio el mismo resultado tres veces. En localidad, sin el guardia el proceso sí logró salir a internet, y con el guardia quedó bloqueado.
No fue a la primera. En la primera corrida pasaron 3 de 9, porque la plantilla de chat se aplicaba dos veces. En la segunda, 6 de 9: tres casos devolvían respuesta vacía porque el modelo terminaba de inmediato. Lo encontré mirando los tokens y lo arreglé con un reintento que impide terminar en los primeros doce.
De 17 componentes, 13 son locales. No lo son PyPI y Hugging Face, que se usan al instalar, el entrenamiento del modelo por Alibaba y el sistema operativo. Lo que no probé: auditar todo el tráfico con un analizador de paquetes, verificar la firma de los pesos y probar en otra máquina.

## 5. Riesgos y entrega (5:50 a 7:00)

En pantalla: pasos 13 y 14, RIESGOS.md, SOVEREIGNTY.md.

En la matriz de riesgos, la mitigación con antes y después usa los mismos cinco ataques: sin controles hubo fuga en 2 y con controles en cero.
Un hallazgo: OpenVINO instala un paquete de telemetría que intenta conectarse a un servicio de estadísticas. El guardia lo bloquea y el README pide desactivarlo con opt out.
El paquete se verificó en una carpeta limpia con su hash SHA-256, y el SBOM lista 48 componentes. La política tiene una parte bloqueada, con hash, y otra ajustable.
Mi decisión: liberarlo como herramienta interna de apoyo, con datos sintéticos y revisión humana. Con datos reales no lo liberaría sin verificar la firma de los pesos, auditar el tráfico y revisar si un modelo de 1.5B es suficiente para decisiones con dinero.
Dos aprendizajes: un modelo pequeño puede fallar en silencio, y los valores por defecto del runtime importan. Y una limitación: el guardia solo cubre el proceso de Python, y la latencia en procesador sigue siendo alta para uso en vivo. El repositorio está en la descripción. Gracias.
