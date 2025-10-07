{ pkgs ? import <nixpkgs> {} }:

pkgs.mkShell {
    name = "beai-project-env";
    packages = with pkgs; [
        python312
        rye
    ];

    shellHook = ''
        echo "BeAI development environment"
        
        which python3
    '';
}