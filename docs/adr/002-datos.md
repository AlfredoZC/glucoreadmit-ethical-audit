# ADR 002: Datos: UCI Diabetes 130-US crudo + Obermeyer sintético + OMS Bolivia

Estado: aceptada · Fecha: 2026-12-01

## Contexto
Se necesitan datos reales, con atributos sensibles, de libre acceso. La mayoría de los datasets de reingreso diabético son copias del UCI.

## Decisión
Dataset principal: UCI 296 en su versión cruda (CC BY 4.0), descargado del repositorio oficial de UCI. Complementos: datos sintéticos de Obermeyer et al. (2019) para el sesgo de etiqueta, sin redistribuirlos; OMS GHO Bolivia y CMS HRRP como contexto.

## Alternativas descartadas
Versión preprocesada de Fairlearn/OpenML (resta trabajo propio y su descarga devuelve 404); MIMIC-IV (requiere credencial PhysioNet, semanas); Synthea (sesgo artificial); copias de Kaggle/OpenML (no aportan datos nuevos).

## Consecuencias
Población de EE. UU. 1999–2008: límite de transferibilidad a Bolivia, declarado como limitación.
