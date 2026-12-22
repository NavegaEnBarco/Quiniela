# Motor predictivo 1-X-2

Motor interpretable inicial para LaLiga (SP1) y Premier League (E0).

## Ejecución
```bash
python -m unittest -v test_motor_predictivo.py
python motor_predictivo.py football_output/EPL_2627.json football_output/LALIGA_2627.json --output predicciones.json
```

## Método
- Filtra exclusivamente partidos terminados de la misma competición y con fecha estrictamente anterior al encuentro objetivo.
- Estima tasas de gol local/visitante con suavizado hacia la media de la competición.
- Calcula 1-X-2 mediante distribución de Poisson independiente (0–8 goles).
- Si existen cuotas prepartido válidas, combina probabilidades del modelo y probabilidades implícitas sin margen normalizadas (65% modelo / 35% mercado).
- Si hay menos de seis partidos previos en la competición, devuelve `insufficient_history`.

## Límites conocidos
- Es una primera línea base, no un modelo entrenado ni validado para rentabilidad.
- El importador CSV no aporta hora exacta ni número oficial de jornada; por tanto, el corte temporal usa fecha y `matchday` queda nulo.
- Las cuotas históricas pueden no existir para partidos recientes o pendientes. En esos casos se usa solo el modelo.
- Antes de usarlo para boletos reales hay que ejecutar backtesting cronológico, medir Brier score, log-loss y calibración, y compararlo con una predicción de mercado.
