import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import os

class AeroNetML:
    def __init__(self):
        self.anomaly_model = RandomForestClassifier(n_estimators=100, random_state=42)
        self.anomaly_labels = ['Normal', 'Battery Anomaly', 'Route Anomaly', 'Sensor Spike']
        self._train_synthetic_anomaly_model()

    def _train_synthetic_anomaly_model(self):
        """Generates synthetic telemetry data and trains the classifier"""
        np.random.seed(42)
        n_samples = 1000
        
        # Features: battery_drop, speed, route_deviation
        X = np.random.rand(n_samples, 3) 
        y = np.zeros(n_samples, dtype=int) 
        
        for i in range(n_samples):
            if X[i, 0] > 0.8: y[i] = 1 
            elif X[i, 2] > 0.8: y[i] = 2 
            elif X[i, 1] > 0.9: y[i] = 3 
                
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        self.anomaly_model.fit(X_train, y_train)
        
    def detect_anomaly(self, battery_drop, speed, route_deviation):
        """For Abdullah: Step 18 Simulation Trigger"""
        features = np.array([[battery_drop, speed, route_deviation]])
        pred_idx = self.anomaly_model.predict(features)[0]
        return self.anomaly_labels[pred_idx]

    def predict_demand(self, hour, temp, zone_density):
        """For Saif: Fleet Selection Integration"""
        base_demand = (zone_density / 1000) * 5
        peak_multiplier = 1.5 if 8 <= hour <= 18 else 0.8
        return int(base_demand * peak_multiplier)

# Instantiate for easy import in main.py
pipeline = AeroNetML()
print("[ML Pipeline] Initialized and ready for simulation loop.")