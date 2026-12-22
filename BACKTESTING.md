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

## Prueba fuera de muestra por temporada

Para reservar una temporada completa como periodo de prueba, sin evaluarla durante el análisis de desarrollo:

```bash
python backtesting.py football_output/*.json --test-season 2025-2026 --output football_output/backtesting_holdout_2025-2026.json
```

El historial del modelo puede incluir temporadas anteriores y partidos anteriores de la temporada de prueba. Nunca incluye el resultado del propio partido ni encuentros de la misma fecha o posteriores. El informe contiene exclusivamente partidos de la temporada indicada. La temporada debe elegirse antes de examinar sus métricas; no se debe cambiar repetidamente para buscar el mejor resultado.

## Optimización del peso modelo/mercado

El script `optimizador.py` busca el peso del mercado entre 0 % y 100 % en pasos de 5 %, minimizando Brier score en predicciones cronológicas de las temporadas anteriores. Después congela ese peso y lo evalúa en una temporada holdout independiente.

```bash
python optimizador.py football_output/*.json --holdout-season 2026-2027 --output football_output/optimizacion.json
```

No se debe escoger el peso mirando el resultado del holdout. Si se cambia el modelo o se reajusta el peso tras ver ese resultado, esa temporada deja de ser una prueba independiente y habrá que reservar una temporada nueva.
