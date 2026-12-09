# FSKX version of demo_model.py. Injected by the FSKX tool (sim.sedml):
#   INPUT:    initial_count, selected_temp, selected_pH
#   CONSTANT: optimal_temp, min_temp, max_temp, optimal_pH, min_pH, max_pH, max_growth_rate
# Results (OUTPUT): population, growth_rate, doubling_time
import numpy as np
from scipy.integrate import odeint

class SalmonellaGrowthModel:
    """
    A model for Salmonella growth that incorporates temperature and pH dependencies.
    Based on modified Gompertz equation and Ratkowsky model.
    """
    def __init__(self):
        # Model parameters (derived from literature) - CONSTANT parameters, injected by the FSKX tool
        self.optimal_temp = optimal_temp          # Optimal growth temperature (°C)
        self.min_temp = min_temp                  # Minimum growth temperature (°C)
        self.max_temp = max_temp                  # Maximum growth temperature (°C)
        self.optimal_pH = optimal_pH              # Optimal pH for growth
        self.min_pH = min_pH                      # Minimum pH for growth
        self.max_pH = max_pH                      # Maximum pH for growth
        self.max_growth_rate = max_growth_rate    # Maximum specific growth rate (per hour) at optimal conditions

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

# --- was the body of `if __name__ == "__main__":` (guard removed, parameter values moved to sim.sedml) ---
# Initialize the model
model = SalmonellaGrowthModel()

# Simulation parameters
time_hours = np.linspace(0, 24, 100)  # 24-hour simulation

# Single condition growth curve
population = model.simulate_growth(initial_count, time_hours, selected_temp, selected_pH)
growth_rate = model.growth_rate(selected_temp, selected_pH)
doubling_time = np.log(2) / growth_rate if growth_rate > 0 else float('inf')

print(f"Simulation complete. Growth model parameters:")
print(f"Temperature range: {model.min_temp}°C - {model.max_temp}°C (optimal: {model.optimal_temp}°C)")
print(f"pH range: {model.min_pH} - {model.max_pH} (optimal: {model.optimal_pH})")
print(f"Maximum growth rate: {model.max_growth_rate} per hour")
