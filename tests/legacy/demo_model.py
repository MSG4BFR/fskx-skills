import numpy as np
import matplotlib.pyplot as plt
from scipy.integrate import odeint

class SalmonellaGrowthModel:
    """
    A model for Salmonella growth that incorporates temperature and pH dependencies.
    Based on modified Gompertz equation and Ratkowsky model.
    """
    def __init__(self):
        # Model parameters (derived from literature)
        self.optimal_temp = 37.0  # Optimal growth temperature (°C)
        self.min_temp = 5.2       # Minimum growth temperature (°C)
        self.max_temp = 46.2      # Maximum growth temperature (°C)
        self.optimal_pH = 7.0     # Optimal pH for growth
        self.min_pH = 3.8         # Minimum pH for growth
        self.max_pH = 9.5         # Maximum pH for growth
        self.max_growth_rate = 0.8  # Maximum specific growth rate (per hour) at optimal conditions

    def temp_effect(self, temp):
        """Calculate temperature effect on growth rate (Ratkowsky-type model)"""
        if temp <= self.min_temp or temp >= self.max_temp:
            return 0
        
        # Calculate normalized temperature effect
        temp_factor = ((temp - self.min_temp) * (1 - np.exp(0.1 * (temp - self.max_temp)))) / \
                      ((self.optimal_temp - self.min_temp) * (1 - np.exp(0.1 * (self.optimal_temp - self.max_temp))))
        
        return max(0, temp_factor)

    def pH_effect(self, pH):
        """Calculate pH effect on growth rate (bell-shaped model)"""
        if pH <= self.min_pH or pH >= self.max_pH:
            return 0
        
        # Calculate normalized pH effect
        if pH <= self.optimal_pH:
            pH_factor = (pH - self.min_pH) / (self.optimal_pH - self.min_pH)
        else:
            pH_factor = (self.max_pH - pH) / (self.max_pH - self.optimal_pH)
        
        return max(0, pH_factor)

    def growth_rate(self, temp, pH):
        """Calculate the specific growth rate based on temp and pH"""
        return self.max_growth_rate * self.temp_effect(temp) * self.pH_effect(pH)

    def growth_model(self, N, t, temp, pH):
        """Differential equation for population growth"""
        mu = self.growth_rate(temp, pH)
        dNdt = mu * N
        return dNdt

    def simulate_growth(self, initial_count, time_points, temp, pH):
        """Simulate bacterial growth over time"""
        args = (temp, pH)
        population = odeint(self.growth_model, initial_count, time_points, args=args)
        return population.flatten()

# Example usage
if __name__ == "__main__":
    # Initialize the model
    model = SalmonellaGrowthModel()
    
    # Simulation parameters
    initial_count = 1000  # Initial bacterial count (CFU/ml)
    time_hours = np.linspace(0, 24, 100)  # 24-hour simulation
    
    # Compare growth at different temperatures with optimal pH
    temps = [15, 25, 37, 42]
    optimal_pH = 7.0
    
    plt.figure(figsize=(12, 10))
    
    # Temperature effect plot
    plt.subplot(2, 2, 1)
    for temp in temps:
        population = model.simulate_growth(initial_count, time_hours, temp, optimal_pH)
        plt.semilogy(time_hours, population, label=f'{temp}°C')
    
    plt.xlabel('Time (hours)')
    plt.ylabel('Bacterial count (CFU/ml)')
    plt.title('Salmonella Growth at Different Temperatures (pH 7.0)')
    plt.legend()
    plt.grid(True, which="both", ls="--")
    
    # pH effect plot
    plt.subplot(2, 2, 2)
    pHs = [4.5, 6.0, 7.0, 8.5]
    optimal_temp = 37.0
    
    for pH in pHs:
        population = model.simulate_growth(initial_count, time_hours, optimal_temp, pH)
        plt.semilogy(time_hours, population, label=f'pH {pH}')
    
    plt.xlabel('Time (hours)')
    plt.ylabel('Bacterial count (CFU/ml)')
    plt.title(f'Salmonella Growth at Different pH Values ({optimal_temp}°C)')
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
    
    # Single condition growth curve
    plt.subplot(2, 2, 4)
    selected_temp = 37.0
    selected_pH = 6.5
    population = model.simulate_growth(initial_count, time_hours, selected_temp, selected_pH)
    
    plt.semilogy(time_hours, population)
    plt.xlabel('Time (hours)')
    plt.ylabel('Bacterial count (CFU/ml)')
    growth_rate = model.growth_rate(selected_temp, selected_pH)
    doubling_time = np.log(2) / growth_rate if growth_rate > 0 else float('inf')
    plt.title(f'Growth at {selected_temp}°C, pH {selected_pH}\n'
              f'(Growth rate: {growth_rate:.3f}/h, Doubling time: {doubling_time:.1f}h)')
    plt.grid(True, which="both", ls="--")
    
    plt.tight_layout()
    plt.savefig('salmonella_growth_model.png', dpi=300)
    plt.show()
    
    print(f"Simulation complete. Growth model parameters:")
    print(f"Temperature range: {model.min_temp}°C - {model.max_temp}°C (optimal: {model.optimal_temp}°C)")
    print(f"pH range: {model.min_pH} - {model.max_pH} (optimal: {model.optimal_pH})")
    print(f"Maximum growth rate: {model.max_growth_rate} per hour")