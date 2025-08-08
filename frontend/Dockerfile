# Step 1: Use official Node.js image (v20.18.1)
FROM node:20.18.1-alpine as build

# Set working directory
WORKDIR /app


# Copy package.json, package-lock.json, and .env
COPY package*.json .env ./

# install dependencies
RUN npm install --legacy-peer-deps

# Copy the rest of the application files
COPY . .

# Build the React app (Vite will inject .env variables)
RUN npm run build

# Step 2: Serve the React app using a simple HTTP server
FROM node:20.18.1-alpine

# Install serve to serve the build folder
RUN npm install -g serve

# Set working directory
WORKDIR /app

# Copy the build directory from the previous step
COPY --from=build /app/build /app/build

# Expose port 3000
EXPOSE 3002

# Start the React app with serve
CMD ["serve", "-s", "build", "-l", "3002"]
