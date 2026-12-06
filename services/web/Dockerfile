# web: stage 1 builds the React app into static files, stage 2 serves them with nginx.
# Only the build result (dist/) reaches the final image: no Node.js, no node_modules.

# The official node image from AWS's mirror of Docker Hub: Docker Hub itself downloads very slowly from here.
FROM public.ecr.aws/docker/library/node:22-alpine AS build
WORKDIR /app
# Dependencies first: Docker caches this layer until package.json / package-lock.json change,
# so editing the code does not reinstall everything.
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
# The config is copied into the image (not mounted), so the container always sees the full file.
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
