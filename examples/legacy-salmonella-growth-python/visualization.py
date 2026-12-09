import matplotlib.pyplot as plt

# Plot code of demo_model.py, unchanged except: (1) no savefig/show, (2) the sweep variables
# optimal_pH/optimal_temp of the original were renamed sweep_pH/sweep_temp (those names are
# CONSTANT parameters now), (3) loop results are not called `population` (an OUTPUT).
plt.figure(figsize=(12, 10))

# Temperature effect plot
plt.subplot(2, 2, 1)
temps = [15, 25, 37, 42]
sweep_pH = 7.0
for temp in temps:
    pop_curve = model.simulate_growth(initial_count, time_hours, temp, sweep_pH)
    plt.semilogy(time_hours, pop_curve, label=f'{temp}°C')

plt.xlabel('Time (hours)')
plt.ylabel('Bacterial count (CFU/ml)')
plt.title('Salmonella Growth at Different Temperatures (pH 7.0)')
plt.legend()
plt.grid(True, which="both", ls="--")

# pH effect plot
plt.subplot(2, 2, 2)
pHs = [4.5, 6.0, 7.0, 8.5]
sweep_temp = 37.0

for pH in pHs:
    pop_curve = model.simulate_growth(initial_count, time_hours, sweep_temp, pH)
    plt.semilogy(time_hours, pop_curve, label=f'pH {pH}')

plt.xlabel('Time (hours)')
plt.ylabel('Bacterial count (CFU/ml)')
plt.title(f'Salmonella Growth at Different pH Values ({sweep_temp}°C)')
plt.legend()
plt.grid(True, which="both", ls="--")

# Growth rate heat map
plt.subplot(2, 2, 3)
temp_range = np.linspace(model.min_temp, model.max_temp, 50)
pH_range = np.linspace(model.min_pH, model.max_pH, 50)

growth_rates = np.zeros((len(temp_range), len(pH_range)))
for i, temp in enumerate(temp_range):
    for j, pH in enumerate(pH_range):
        growth_rates[i, j] = model.growth_rate(temp, pH)

X, Y = np.meshgrid(pH_range, temp_range)
contour = plt.contourf(X, Y, growth_rates, 20, cmap='viridis')
plt.colorbar(contour, label='Growth rate (per hour)')
plt.xlabel('pH')
plt.ylabel('Temperature (°C)')
plt.title('Salmonella Growth Rate as Function of Temperature and pH')

# Single condition growth curve (computed by the model script)
plt.subplot(2, 2, 4)
plt.semilogy(time_hours, population)
plt.xlabel('Time (hours)')
plt.ylabel('Bacterial count (CFU/ml)')
plt.title(f'Growth at {selected_temp}°C, pH {selected_pH}\n'
          f'(Growth rate: {growth_rate:.3f}/h, Doubling time: {doubling_time:.1f}h)')
plt.grid(True, which="both", ls="--")

plt.tight_layout()
