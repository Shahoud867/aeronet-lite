import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, confusion_matrix, mean_absolute_error, mean_squared_error
import os

class AeroNetML:
    def __init__(self):
        self.anomaly_model = RandomForestClassifier(n_estimators=100, random_state=42)
        self.demand_model = RandomForestRegressor(n_estimators=100, random_state=42)
        self.anomaly_labels = ['Normal', 'Battery Anomaly', 'Route Anomaly', 'Sensor Spike']
        self._train_synthetic_anomaly_model()
        self._train_demand_model()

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
        
        # 1. Random Forest (Primary)
        self.anomaly_model.fit(X_train, y_train)
        rf_pred = self.anomaly_model.predict(X_test)
        rf_acc = accuracy_score(y_test, rf_pred)
        
        # 2. KNN (Comparison)
        knn = KNeighborsClassifier(n_neighbors=5)
        knn.fit(X_train, y_train)
        knn_acc = accuracy_score(y_test, knn.predict(X_test))
        
        # 3. Naive Bayes (Comparison)
        nb = GaussianNB()
        nb.fit(X_train, y_train)
        nb_acc = accuracy_score(y_test, nb.predict(X_test))
        
        print("--- Anomaly Classifier Evaluation (Multi-Model) ---")
        print(f"Random Forest Acc: {rf_acc:.4f}")
        print(f"KNN Accuracy:      {knn_acc:.4f}")
        print(f"Naive Bayes Acc:   {nb_acc:.4f}")
        print("\nConfusion Matrix (Random Forest):\n", confusion_matrix(y_test, rf_pred))
        print("--------------------------------------------------")

    def _train_demand_model(self):
        """Trains the demand forecasting model using Bike Sharing dataset"""
        csv_path = 'data/raw/train.csv'
        if not os.path.exists(csv_path):
            print(f"Dataset {csv_path} not found. Skipping demand model training.")
            return
            
        df = pd.read_csv(csv_path)
        df['datetime'] = pd.to_datetime(df['datetime'])
        df['hour'] = df['datetime'].dt.hour
        
        # Simple feature engineering
        features = ['hour', 'temp', 'humidity']
        X = df[features]
        y = df['count']
        
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # Linear Regression
        lr = LinearRegression()
        lr.fit(X_train, y_train)
        lr_pred = lr.predict(X_test)
        lr_mae = mean_absolute_error(y_test, lr_pred)
        lr_rmse = np.sqrt(mean_squared_error(y_test, lr_pred))
        
        # Random Forest Regression
        rf = RandomForestRegressor(n_estimators=100, random_state=42)
        rf.fit(X_train, y_train)
        rf_pred = rf.predict(X_test)
        rf_mae = mean_absolute_error(y_test, rf_pred)
        rf_rmse = np.sqrt(mean_squared_error(y_test, rf_pred))
        
        print("--- Demand Forecasting Evaluation ---")
        print(f"Linear Regression   - MAE: {lr_mae:.2f}, RMSE: {lr_rmse:.2f}")
        print(f"Random Forest Reg   - MAE: {rf_mae:.2f}, RMSE: {rf_rmse:.2f}")
        print("-------------------------------------")
        
        # Use Random Forest as the primary model
        self.demand_model = rf
        
    def detect_anomaly(self, battery_drop, speed, route_deviation):
        """For Abdullah: Step 18 Simulation Trigger"""
        features = np.array([[battery_drop, speed, route_deviation]])
        pred_idx = self.anomaly_model.predict(features)[0]
        return self.anomaly_labels[pred_idx]

    def predict_demand(self, hour, temp, humidity):
        """Predict expected demand based on time and weather."""
        features = pd.DataFrame({'hour': [hour], 'temp': [temp], 'humidity': [humidity]})
        try:
            # Check if model is fitted
            return int(max(0, self.demand_model.predict(features)[0]))
        except Exception:
            # Fallback if model is not fitted (e.g. CSV missing)
            baseline = 50
            if hour in [8, 9, 12, 13, 17, 18, 19]:
                baseline = 150
            return baseline

# Instantiate for easy import in main.py
pipeline = AeroNetML()
print("[ML Pipeline] Initialized and ready for simulation loop.")