{ python3Packages }:

python3Packages.buildPythonPackage rec {
  pname = "kaiterra-async-client";
  version = "1.1.0";
  pyproject = true;

  src = python3Packages.fetchPypi {
    inherit pname version;
    hash = "sha256-Wap+yJaIIwPfOUtbVijr85BU3F/JIN2p7nRWW3tsPP8=";
  };

  build-system = [ python3Packages.setuptools ];
  dependencies = [ python3Packages.aiohttp ];

  doCheck = false;
  pythonImportsCheck = [ "kaiterra_async_client" ];
}
