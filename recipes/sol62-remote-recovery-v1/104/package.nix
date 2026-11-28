{
  rustPlatform,
  fetchFromGitHub,
}:

rustPlatform.buildRustPackage rec {
  pname = "openai-harmony";
  version = "0.0.4";

  src = fetchFromGitHub {
    owner = "openai";
    repo = "harmony";
    rev = "v${version}";
    hash = "sha256-2LOrMLrNR1D3isbjiv5w+1Ni9IMwMEPPTOnG1rm//ag=";
  };

  cargoHash = "sha256-tQq6PFMYghIfJu8CddbXFKXxr41GJaElbCCQuSpnaqk=";

  # Avoid expensive LLVM optimization within the build time limit.
  env.CARGO_PROFILE_RELEASE_OPT_LEVEL = "0";

  # Encoding tests need tokenizer data that is not available in the sandbox.
  doCheck = false;
}
