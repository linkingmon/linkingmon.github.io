# linkingmon.github.io

## Updating the recipe archive

1. Add one Cookpad recipe URL per line to `Recipe/recipe_urls.txt`.
2. From the repository root, run:

   ```sh
   python3 Recipe/sync_recipes.py
   ```

The sync script uses only Python's standard library. It downloads recipes that are
not already cached, stores their images locally, and rebuilds `/Recipe/` as static
HTML. Use `--refresh` to refetch every URL, or `--build-only` to rebuild without
network access.
