# Backtesting profesional (walk-forward)

## Ejecución
```bash
python -m unittest -v test_importar_ligas.py test_motor_predictivo.py test_backtesting.py
python importar_ligas.py --seasons 5
python backtesting.py football_output/*.json --output football_output/backtesting.json
```

## Protocolo
- Orden cronológico; no hay mezcla aleatoria ni entrenamiento con partidos futuros.
- Para cada partido objetivo, el motor solo recibe resultados terminados de la misma competición con fecha estrictamente anterior.
- Los partidos del mismo día quedan excluidos del historial porque el CSV de origen no aporta hora exacta. Esto evita introducir resultados de un encuentro que quizá se jugó después.
- Se descartan evaluaciones sin el mínimo de seis partidos previos.
- Se comparan tres referencias: motor sin cuotas, motor combinado con cuotas y mercado normalizado sin margen.
- Métricas: accuracy (acierto del signo más probable), Brier multicategoría (menor es mejor), log-loss (menor es mejor) y calibración por intervalos de confianza.
- Se informa globalmente, por competición y por temporada.

## Interpretación y límites
El informe indica cuántos partidos se pudieron evaluar. Las métricas del mercado usan únicamente partidos con las tres cuotas disponibles. Las métricas de modelo combinado incluyen también los partidos sin cuotas, donde el combinado coincide con el modelo puro.

Este backtest es una evaluación histórica retrospectiva, no una prueba de rentabilidad ni una garantía de aciertos futuros. No se optimizan pesos ni parámetros con el mismo periodo evaluado. Para una evaluación realmente fuera de muestra, el siguiente paso será separar temporadas de desarrollo y prueba, fijar los parámetros antes del periodo de prueba y añadir intervalos de confianza y análisis por rangos de cuotas.

## Limitación temporal
La fuente football-data.co.uk no incluye hora exacta de inicio. El corte estricto por fecha es conservador, pero pierde información de partidos anteriores disputados el mismo día. Para evitar fuga temporal dentro de una jornada se necesitará una fuente con timestamps fiables.
